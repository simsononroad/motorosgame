# Asztali (Rust) változat – haladás

Mappa: `desktop/` (lib `motor` + `pecel-moto` program + `arany` teszt). Fordítás: `bash tools/desktop.sh linux|windows|check|test`. Arany teszt: `bash tools/desktop/arany.sh <n>`, mind a hat egyszerre: `… mind` (webes kód Node alatt → `.cache/arany/a<n>.json` → Rust összeveti).
Szabályok: minden modul a webes párja nevét viseli; f64-ben számol, a típusos tömbök f32/i8/u8 kerekítését megtartja (`as f32`); `jround` = Math.round, `or(v,d)` = `v || d`; irányok, előjelek a `docs/ARCHITECTURE.md` szerint.

| Webes modul | Rust | Állapot |
|---|---|---|
| noise, bundle, worldData, terrain, meshBuilder, surface+earcut, graph, randomWorld | `world/*` | kész (arany1) |
| specs, tuning, model | `bikes/*` | kész (arany2, arany6) |
| collide, physics, solid, routes | `game/*` | kész (arany3) |
| obslib, obstacles, course, driver, raceCore | `game/*` | kész (arany4, `examples/verseny`) |
| cars, traffic | `game/*` | kész (arany5) |
| rider | `game/rider.rs` | kész (arany6) |
| crash, actor, camera, input, settings, save, pad | `game/*` | kész, a próbafutamok használják; valódi kontroller nem volt |
| chunks, chunkWorker | `world/stream.rs` | kész (`examples/betoltes`) |
| post, sky, textures, materials, world, far, veg, props | `render/*` | kész (`examples/kep`, szemre egyezik) |
| bikeRender, cars, hud | `render/{bike,car,hud}.rs` | kész |
| audio + engine.js | `audio/{synth,mod}.rs` | kész, a motorhang a webessel egyezik (eltérés −142,7 dB vagy kisebb) |
| dashboard | `render/{canvas,dash}.rs` | kész, 22 műszerfal, öt állapotban átlag 0,54–0,61 a 255-ből, a legrosszabb motornál 0,41% erősen eltérő képpont |
| map (ugrás) | `render/map.rs` | kész; külön szálon, 8 sávban rajzol (`worker`, `sheet`), a kész lap húzáskor csúszik |
| solidMat, akadályháló | `render/obs.rs` | kész, 54 fajta |
| race | `game/race.rs` + `main.rs` (`start_race`, `race_tick`, `race_panel`) | kész: hét péceli útvonal és véletlen pálya (`go_world` vált világot), eredménylap |
| ui (főmenü, szabad motorozás, verseny, beállítások, szünet, motorváltás, eredmény) | `menu.rs` (lapok, parancsok) + `render/ui.rs` (gomb, csúszka, kapcsoló, táblázat, görgetés) | kész; egy lap rajza 2–14 ms, csak változáskor |
| garázs: bolt, festés, műhely, mérőpad; szabad módban ugyanez végtelen pénzzel (`Gar.free`, `Save.tun`) | `garage.rs`, `game/dyno.rs`, `render/livery.rs` | kész; a fényezések a webes festőkód kimentett rajzparancsai (`tools/desktop/festes.ts` → `desktop/adat/motor/festes.bin`) |
| editor (pályaszerkesztő) | `editor.rs`, segédvonalak: `render/aid.rs` | kész, a saját pálya versenyezhető és szabad motorozásban is lerakható |
| signs (helységnévtáblák, portálok) | `render/signs.rs` | kész; a tábla iránya a hálóba van sütve, mert az árnyékoló nem forgatja a normálvektort |
| particles + por, füst, szikra (`Game::fx`) | `render/particles.rs`, `main.rs` `fx` | kész; ellenfélnél az élő fizika a `race.core.racers[i].sim`, az `Actor.sim` csak helyőrző |
| tükörkép | `render/scene.rs` `mirror` | kész: 512×170, minden 3. képkocka, csak belső nézetben, 4. fokozatban kikapcsol |
| hud (térkép, utcanév, nevek, súgó) | `osd.rs` | kész; a térkép külön szálon készül (4,7 ms), álló motornál nem rajzol |
| ellenfelek motorhangja | `audio/mod.rs` (`Rival`, `OppV`) | kész, a négy legközelebbi szól |

## Tudnivalók
- A `render/programok.json` sorszámai kódba vannak írva (`lib.at(9)` mélység, 11 autó, 12–20 motor, 35–38, 39 akadály, 40 példányosított akadály). Új kimentés (`bt tools/desktop/kinyer.mjs` → `.cache/kinyer`) más sorrendű lehet: csak a változott programot írd át a régi helyére, újat a végére tegyél.
- Motoradatok: `bt tools/desktop/motoradat.mjs`; hangpróba: `bt tools/desktop/hangproba.mjs`; műszerfalak összemérése: `bt tools/desktop/muszer.mjs` (webes rajzok a `tools/desktop/muszer.json` öt állapotában), a `muszer <mappa> <állapotfájl>` példa (asztali rajzok), majd `$PY tools/desktop/elteres.py <mappa>/<állapot>`.
- Önellenőrzés ablak nélkül: `pecel-moto --proba kép.png` (vezetés), `… --proba kép.png <útvonal> [mp]` (verseny géppel vezetve). Útvonalak: belvaros, dombok, m0kor, m0, isaszeg, maglod, kistarcsa; bármi más (pl. `rnd`): véletlen pálya.
- Menü végigjárása ablak nélkül: `pecel-moto --proba kép.png menu` (minden lapról kép, kattintás, csúszka, indulás, szünet, térkép, motorváltás). Ablakos menü rejtve: `MOTO_REJTVE=9 MOTO_MENU=1`.
- További próbák ablak nélkül: `… --proba kép.png garazs`, `… szerkeszto`, `… latvany [tabla|akadaly|por|tukor]`, `… kijelzo [szabad|szabaly|allo|verseny]`; a részek egyszerre is futtathatók, külön `MOTO_MENTES` mappával. A `latvany tabla` a `.cache/tmp/tabla-kep.json` helyeit használja (`bt tools/desktop/tabla-web.mjs` készíti, ez menti ki a tábla és a részecske látványprogramját is a `programok.json` végére: 41 `sign`, 42 `particle`).
- Tolatás: álló motornál a 0,45 mp-ig tartott hátsó fék tolat (`Assist.rev`). Ahol a program fékez (rajtrács, célba érés után, menü), ott a `rev` legyen hamis.
- Műszerfalak a futó játékban: `pecel-moto --proba kép.png muszerek [motor,motor…]` (külső és belső nézet).
- Gyors fordítás munka közben: `bash tools/desktop.sh gyors --bin pecel-moto` → `.cache/target/gyors/` (12–26 mp); kiadni mindig `kiad.sh`-val kell.
- Képernyőrétegek (`Hud::set/draw`): 0 nagy fokozatszám, 1 üzenet, 2 betöltés, 3 térképlap, 4–5 verseny, 6 térkép háttere, 7 fejléc, 8 célkereszt, 9 lépték, 10 menülap, 11 sötétítés, 12 a főmenü álló háttere, 13 szerkesztő, 14 kis térkép, 15 utcanév, 16 súgó, 17–27 nevek; a sarokműszer a `Hud::gauge`.
- Környezeti változók próbához: `MOTO_KIS=1` 640×360; `MOTO_CEL=1` a cél elé teszi a motort; `MOTO_NEZ=1` minden akadályfajtáról képet ment; `MOTO_REJTVE=<mp>` rejtett ablak, képkockaszám; `MOTO_MENTES=<mappa>` külön mentés (próbánál mindig: `$MOTO/.cache/tmp/ment`).
- Sebesség a T14s-en 1920×1080-ban, akkumulátorról, tükörrel, kis térképpel és ellenfélhanggal: szabad motorozás 9,8–13,0, belső nézet 12,6, verseny 10,2 (leghosszabb 34), térkép húzás közben 17,0 ms képenként; ablakban 60 FPS.
- Sebesség a régi gépen 1920×1080-ban: szabad motorozás 17,9–18,7, verseny 18,6–20,9 ms képenként.
