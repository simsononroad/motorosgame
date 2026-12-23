# Pécel Moto

3D motoros játék Pécel és környéke valódi térképén: 17,4 × 17,9 km, 22 motor, versenyek, kikapcsolható akadályok, garázs, pályaszerkesztő. Szabad motorozásban minden motor végtelen pénzzel tuningolható. A felület magyar.

Asztali játék: Rust és OpenGL, böngésző nélkül, a `desktop/` mappában. (A korábbi böngészős változat a git-előzményekben, az `a600218` mentésben található meg.)

## Kész játék

A GitHub minden változás után elkészíti a játékot Windowsra és Linuxra, egy csomagban: Actions → a legutóbbi futás → Artifacts → `pecel-moto.zip`. Kicsomagolás után:

- Windows: `pecel-moto.exe`
- Linux: `./pecel-moto` (Ubuntu 24.04, Debian 13, Fedora 40 vagy újabb)

Az `adat` mappának a program mellett kell maradnia.

## Fordítás

```bash
bash tools/desktop/kiad.sh
```

Az `asztali/` mappába készíti el a játékot arra a rendszerre, amelyen fut. Windowson Rust (MSVC) és Git Bash kell hozzá. Linuxon Rust 1.93, valamint az ALSA és az udev fejlesztői csomagja (Ubuntun `libasound2-dev` és `libudev-dev`). Az első fordítás letölti a Rust-csomagokat, minden kimenet a projekt mappájában marad.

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
| `desktop/` | a játék |
| `public/` | térkép, modellek, textúrák, hangok |
| `tools/` | a térkép, a motorok és a hangok előállítása, próbák |
| `docs/` | felépítés, haladás, munkanapló |
| `statisztika.html` | a készítés naplója képekkel |

Részletek: [felépítés](docs/ARCHITECTURE.md), [asztali változat](docs/ASZTALI.md), [hol tart a munka](docs/FOLYTATAS.md).

## Források

- Térkép: © OpenStreetMap közreműködők, ODbL. A térképről hiányzó házak alaprajza: Microsoft Global ML Building Footprints, ODbL. A házak magassága, tetőformája és színe többnyire becsült.
- Textúrák és égbolt: Poly Haven, CC0.
- Betűk: Ubuntu Sans, Liberation, DejaVu, a saját szabad licencük szerint.
- A motorok saját modellek. A márka- és típusnevek a tulajdonosaiké, a játék nem áll kapcsolatban a gyártókkal.
