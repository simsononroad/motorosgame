# Pécel Moto

3D motoros játék Pécel és környéke valódi térképén: 17,4 × 17,9 km, 22 motor, versenyek, kikapcsolható akadályok, garázs, pályaszerkesztő. Szabad motorozásban minden motor végtelen pénzzel tuningolható. A felület magyar.

Két változata van, ugyanazokkal az adatokkal és szabályokkal:

- **Böngészős:** three.js és TypeScript, a `src/` mappában.
- **Asztali:** Rust és OpenGL, böngésző nélkül, a `desktop/` mappában.

## Böngészős változat

Node.js 20.19 vagy újabb kell hozzá.

```bash
npm install
npm run build
node jatek.mjs
```

A játék a http://127.0.0.1:5210/ címen nyílik meg. A böngészőben legyen bekapcsolva a hardveres gyorsítás. Fejlesztés közben: `npm run dev`.

## Asztali változat

Linuxon Rust 1.93, valamint az ALSA és az udev fejlesztői csomagja kell hozzá (Ubuntun `libasound2-dev` és `libudev-dev`).

```bash
bash tools/desktop/kiad.sh
asztali/pecel-moto
```

Az első fordítás letölti a Rust-csomagokat. Minden kimenet a projekt mappájában marad. Az `adat` mappának a program mellett kell maradnia.

## Irányítás

| Billentyű | Mit csinál |
|---|---|
| W / S | gáz / fék |
| A / D | kormányzás |
| Shift / Y | váltás fel / le |
| Szóköz | hátsó fék |
| C | kamera |
| M | térkép |
| G | akadályok lerakása |
| R | visszaállás az útra |
| Esc | szünet |

A gombok a beállításokban átállíthatók, és van automata váltó is.

## Mappák

| Mappa | Tartalom |
|---|---|
| `src/` | a böngészős játék |
| `desktop/` | az asztali játék |
| `public/` | térkép, modellek, textúrák, hangok |
| `tools/` | a térkép, a motorok és a hangok előállítása, próbák |
| `docs/` | felépítés, haladás, munkanapló |
| `statisztika.html` | a készítés naplója képekkel |

Részletek: [felépítés](docs/ARCHITECTURE.md), [asztali változat](docs/ASZTALI.md), [hol tart a munka](docs/FOLYTATAS.md).

## Források

- Térkép: © OpenStreetMap közreműködők, ODbL. A térképről hiányzó házak egy része pótolt, nem valódi alaprajz.
- Textúrák és égbolt: Poly Haven, CC0.
- Betűk: Ubuntu Sans, Liberation, DejaVu, a saját szabad licencük szerint.
- A motorok saját modellek. A márka- és típusnevek a tulajdonosaiké, a játék nem áll kapcsolatban a gyártókkal.
