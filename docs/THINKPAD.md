# Folytatás a ThinkPaden

## 1. Átmásolás
1. Másold át ezt a két fájlt pendrive-on vagy hálózaton: `atvitel/pecelmoto-2026-12-23.tar.gz` és a mellette lévő `.sha256`.
2. A ThinkPaden abban a mappában, ahová másoltad, ellenőrizd, hogy ép-e:
   ```bash
   sha256sum -c pecelmoto-2026-12-23.tar.gz.sha256
   ```
3. Csomagold ki:
   ```bash
   tar -xzf pecelmoto-2026-12-23.tar.gz
   ```

Egy `motorozás` mappa lesz belőle. Bárhová teheted, a programok nem függnek a helyétől. Minden benne van: forráskód, térkép, modellek, kész játék, statisztika, állásleírás.

## 2. Csak játszani szeretnél

**Webes változat, ez a teljes játék.** Node.js 20.19 vagy újabb kell hozzá. A `motorozás` mappában:
```bash
node jatek.mjs
```
Megnyitja a böngészőt a http://127.0.0.1:5210/ címen. Leállítás: Ctrl+C. A böngészőben legyen bekapcsolva a hardveres gyorsítás, enélkül a processzor rajzol, és nagyon lassú.

**Asztali változat, ez még nem teljes.** Szabad motorozás, térkép ugrással és verseny van benne a péceli útvonalakon és véletlen pályán; garázs, beállítások és szerkesztő még nincs. Versenyt a szünet lapról (Esc) indíthatsz. Böngésző és telepítés nélkül indul:
- Linux: `asztali/pecel-moto`. 2024-es vagy újabb rendszer kell hozzá (glibc 2.39, például Ubuntu 24.04, Debian 13, Fedora 40).
- Windows: `asztali/pecel-moto.exe`. Linuxon, Wine alatt végigfutott, valódi Windowson még nem próbáltam.
- Az `adat` mappának a program mellett kell maradnia.
- Ha a T14s Snapdragon processzoros, a linuxos program nem indul el rajta. Ott a webes változatot használd.

A mostani mentésed (pénz, motorok, beállítások) a böngészőben van, a csomag nem viszi át. A régi gépen: Beállítások → Verseny → Mentés → „Mentés fájlba”. A ThinkPaden ugyanott: „Mentés betöltése fájlból”.

## 3. A munka folytatása Claude-dal
1. A `motorozás` mappában egyszer futtasd le. Mindent a projektmappába tölt, rendszergazdai jog nem kell:
   ```bash
   bash tools/koltozes/telepit.sh
   ```
2. A végén kiírja, mi van meg. Később ezzel nézheted meg újra:
   ```bash
   bash tools/koltozes/telepit.sh ellenoriz
   ```
3. Nyisd meg a `motorozás` mappát a Claude Code-ban, és írd be: **folytasd**

A régi beszélgetés nem költözik át, és nem is kell: a pontos állás a `docs/FOLYTATAS.md` fájlban van, a statisztika ugyanott folytatódik.

Az asztali változat továbbfejlesztéséhez Rust is kell, ezt külön kell kérni (ellenőrzés után írja ki, mi hiányzik):
```bash
bash tools/koltozes/telepit.sh rust
```

Ha a ThinkPaden Windows van: játszani a fenti módon lehet. A fejlesztőeszközök Linuxra készültek, Windowson WSL alatt érdemes futtatni őket; ezt még nem próbáltam.

## 4. Rövid sebességmérés a T14s-en
A játék magától beáll a géphez, de a T14s valódi sebességét csak azon lehet megmérni. Töltőre dugva:
1. Indítsd el a webes játékot, és a beállításokban kapcsold be a „Képkockaszám kiírása” lehetőséget. A minőség maradjon „Automatikus”.
2. Menj egy percet Pécel központjában forgalommal. Az első fél percben még keresi a megfelelő fokozatot.
3. Írd meg Claude-nak a számot és a processzor típusát. Ha 50 alatt marad, onnan folytatjuk a gyorsítást.
