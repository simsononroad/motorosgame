# Folytatás – itt tartunk

Utolsó állás: 2026-12-24 éjjel, a Windowsos gépen (`D:\DEV\magyarjatek`, Ryzen 5 3600, GTX 1050 Ti): valódi házak az egész térképen, részletesebb házak, élethűbb színek; kiadva az `asztali` mappába. Feltöltve a GitHubra. Egy „folytasd” elég. **Nem kell semmit visszakérdezni**, a sorrend és minden döntés itt van.

**Csak az asztali Rust-játék él.** A felhasználó 2026-12-23 este kérte: „a bongeszos verziot kitudod torolni mivel en csak a rustos verzioval akarok foglalkozni”. A webes játék (`src/`, `index.html`, `jatek.mjs`, vite- és TypeScript-beállítások, böngészős próbák) törölve; a git `a600218` mentésében megvan. A `public/` MARAD: a térkép, a modellek, a textúrák és a hangok az asztali játék adatai. A webes kódra épülő segédprogramok és az arany tesztek is törölve („csak az app legyen es legyen benne windows es linux jatek is”). Webes változatot ne fejlessz és ne állíts vissza kérés nélkül.

**A kész játék egy csomagban tartalmazza a Windowsos és a Linuxos programot** (`pecel-moto.zip`: `pecel-moto.exe`, `pecel-moto`, közös `adat/`). Ezt a GitHub készíti: `.github/workflows/jatek.yml`, minden `main`-re feltöltött változás után; a linuxos programot ott ki is próbálja. **Még nem futott:** az első feltöltés után meg kell nézni, átmegy-e mindhárom lépése, és utána a `feladat ket_rendszer` bejegyzést készre állítani.

## 1. Érvényes szabályok (a felhasználó szavaival)
- „Csak a megadott mappában dolgozhatsz és rendszer szintű parancsokat nem használhatsz. Nem akarom hogy reggelre tönkretedd a gépemet”
- „Ha valamit közben írok neked akkor a jelenlegi munkát attól még rendesen végezd el”
- „Holnap ha a folytas-d ot beírom a statisztikát ugyanúgy folytassa”
- A mappán kívül csak olvasni szabad a már telepített eszközöket (Rust: `~/.rustup`, `~/.cache/motorozas-rust`; Python: `~/.cache/motorozas-venv`). Új fajta letöltéshez engedély kell.
- Az advisor nem kell. Csak azt a programot szabad leállítani, amit én indítottam. Commit/push csak kérésre. 2026-12-23 óta van git-tároló (a felhasználó kérte a GitHubra töltést); a `.gitignore` kihagyja a `dist`, `asztali`, `.cache`, `.eszkoz` és `node_modules` mappát.
- Hangról csak earshot-mérés után szabad állítani valamit, a számmal együtt.
- A telefonjáról is követheti: a fontos képeket SendUserFile-lal küldeni.

## 1/b. Új gép
- Ha nincs `node_modules`: `docs/THINKPAD.md` 3. pont (`bash tools/koltozes/telepit.sh`, Rusthoz `… rust`). Minden útvonalat a `tools/env.sh` ad (`$PY`, `$MOTO_CHROME`, `$MOTO_RUST`, `$MOTO_MINGW`), a `~/.rustup` és társai csak a régi gépen vannak.
- A T14s-en a telepítés kész: rendszer-Rust 1.93 és Node 22 használatban, a hiányzó ALSA/udev fejlesztői csomagot a `.eszkoz/lib` hivatkozásai pótolják. Nincs llvm-mingw, Windowsra ezért a GitHub vagy a Windowsos gép fordít.
- A felhasználó kérése: „Minden gépen jól fusson és a minimum az a thinkpad t14s legyen”. Lemérve 2026-12-23-án, AKKUMULÁTORRÓL: webes Full HD-ben 57–60 FPS, 0. fokozat, 58–91% felbontás; asztali 10–12 ms/kép Full HD-ben 100% felbontással, verseny 10,1 ms, rejtett ablakban (1280×720) 60 FPS. Töltőn és a képernyőn lévő, teljes képernyős ablakkal még nincs mérve.

## 2. Mi működik most
- A főtér utáni körforgalom és mind a 31 körforgalom útja javítva.
- `asztali/pecel-moto` (Linux) és `asztali/pecel-moto.exe` (Windows): natív változat, lásd 4. pont.
- A játék már az **új, egységes útfelülettel** megy (`public/world`, `public/world/surf/*.bin`). A sütés alapból egyből a `public/world`-be ír; próbasütéshez `MOTO_OUT` (hova) és `MOTO_CACHE` (gyorsítótár) adható meg, a játék és a `kep` példa a `MOTO_ADAT` mappából olvas. A 2026-12-24 előtti térkép a git `a600218` mentésében van.

## 3. Térkép: hogyan készül
- `bash tools/world/sut.sh [roads|junctions|surf_a|squares|extras|surf_b]` a megadott lépéstől végigsüti (squares-től kb. 45 mp). Az épületek külön: `$PY tools/world/buildings.py`, utána `sut.sh squares`. Teljes sütés a nyers adatokból, üres gyorsítótárral: `bash tools/world/teljes.sh` (Windowson kb. 15 perc).
- **Valódi házak** (2026-12-24): a térképen nincs többé kitalált ház. 66 960 épület az OSM-ből, 24 922 a Microsoft műholdképből felismert alaprajzaiból (`tools/data/ms_epuletek.json.gz`, nyílt, ODbL; feldolgozza: `tools/world/ms.py`, amely kiszűri az OSM-mel fedésben lévőket, az úton, sínen, vízen, pályán állókat és a 13 m² alattiakat). `buildings.py --osm`: csak OSM. A magasság, a tetőforma és a szín, ahol az OSM nem adja meg, becsült. A Google Térképből másolni vagy arról modellezni a feltételei tiltják. A boltok, a városházák és a kastélyok jelölése az OSM-ből jön (`shop`, `style`, `wcol`, `rcol` tömbök). Ellenőrzés: `$PY -W ignore tools/world/hazcheck.py [régi buildings.bin]`.
- A házak formája futás közben készül: `desktop/src/world/house.rs` (falak, mélyített nyílások, tetők, lépcső, erkély, napelem, kirakat).
- Terek, sportpályák, HÉV-peronok, Kistarcsa: `tools/world/squares.py`. Futásidejű felület: `desktop/src/world/surface.rs`. Egy háromszög ahhoz a chunkhoz tartozik, ahol a súlypontja van, ezért az ütköző és a mintavevő a szomszédokat is nézi (`borderSurface`).
- Ellenőrzés: `$PY tools/world/surfcheck.py` és a korlátmérések (lent). A teljes útellenőrző (`roadcheck.ts`) a webes kóddal együtt törölve; nagyobb térképmunka előtt érdemes Rust-példaként újraírni.
- **Szalagkorlátok** (`tools/world/extras.py`, „szalagkorlát” rész; 2026-12-23 éjjel újraírva a felhasználó képe alapján): autópálya, autóút, ráhajtó mellett pontról pontra a helyi útszélt követi (+0,55 m), 1,6 m-nél keskenyebb elválasztósávban egyetlen közös korlát áll, a becsatlakozásoknál a burkolat tényleges körvonalát kapja, hídon a pályalemez saját korlátja áll. Minden kerítés el van vágva a 256 m-es térképrészek határán, mert egy darabot csak a saját térképrésze rajzol ki, a saját talajával. Mérés: `MOTO_ADAT=$PWD/public .cache/target/gyors/examples/korlat .cache/tmp/korlat.bin` (fordítás: `bash tools/desktop.sh gyors --example korlat`), majd `$PY tools/world/korlat.py .cache/tmp/korlat.bin` és `$PY tools/world/korlat_kereszt.py .cache/tmp/korlat.bin` (ennek 0 metszést kell adnia). Csak a korlátokhoz elég: `$PY -W ignore tools/world/extras.py` (30 mp).
- A párhuzamos részek a `common.py` `Pool()` segédjével indulnak: Linuxon `fork`, Windowson külön folyamat; mindkettőn megy.
- Még finomítandó: távoli fenyők, (−7345,17) körül 1,6 m szinteltérés, 371 OSM-ház sarka lóg az úttestre (régi hiba).

## 4. Állás és hátralévő feladatok (2026-12-23 dél)
**Kész Linuxon: a Rust asztali változat (`desktop/`).** A felhasználó döntése: natív Rust, böngésző nélkül, Linuxra és Windowsra; 2026-12-23 óta ez az egyetlen változat. Modulonkénti állapot, próbák, szabályok: `docs/ASZTALI.md`.

**Műszerfalak:** a sarokban is a motor saját műszerfala van, belső nézetben nincs külön műszer; óra, mph, kilométeróra motoronként mentve (a felhasználó kérése, kész).

**ITT FOLYTASD (2026-12-23 késő este):**
- Legutóbbi kérés kész és kiadva: az M0 szalagkorlátai (lásd 3. pont, „Szalagkorlátok”). Ismert, nem javított: a térkép szélén (pl. M0, x = −8192) az út a semmibe vezet, a motor a láthatatlan úton tovább tud menni; a (−7302, −4929) ráhajtónál kb. 0,5 m szintkülönbség van két összefutó sáv között.
- A játék tartalma: 22 motor vezetővel, forgalom, fizika, bukás, kamerák, hang (az ellenfeleké is), 22 élő műszerfal, térkép ugrással, kis térkép, utcanév, nevek, súgó, verseny a hét péceli útvonalon és véletlen pályán, garázs (bolt, festés, műhely, mérőpad), pályaszerkesztő, táblák és M0-portálok, por, füst, szikra, valódi tükörkép, ellenfelek véletlen gyári fényezéssel. A `NINCS` lista megszűnt, minden beállítás működik. A webes változat törlése előtt mind a 6 arany teszt eltérés nélkül futott.
- A felhasználó kérésére: szabad motorozásban tuning végtelen pénzzel (választólap és szünet menü → Tuning; mentés: `tun`), és kikapcsolható akadályok a versenyeken (verseny lapja vagy Beállítások → Verseny; `S.obst`, `RaceOpt.none`, az egyéni csúcs kulcsa ilyenkor `…|ures`). Próba: `--proba k.png tuning szabad|verseny`, teljes versenyek kép nélkül: `URES=1 … examples/verseny <útvonal> 1 <motor> <nehézség>`.
- GitHub: a felhasználó kérte a feltöltést. A tároló: `https://github.com/gbenjii/magyarjatek`, a `main` ágra megy minden (2026-12-24-én NYILVÁNOS volt). Feltöltés: sima `git push`, a belépést a Windows tárolja; `gh` program nincs. A szerző címe a GitHub noreply címe legyen.
- Windowson (2026-12-23, `D:\DEV\magyarjatek`, Rust 1.100 MSVC) külön letöltött fordító nélkül, natívan fordul: `bash tools/desktop.sh gyors --bin pecel-moto` → `.cache/target/gyors/pecel-moto.exe`. Az ablak nélküli próbák (vezetés, versenyek, menü, garázs, szerkesztő, látvány, kijelző) hibátlanok, látható ablakban a főmenü 220–240 FPS. A `MOTO_REJTVE` próba Windowson nem működik (a rejtett ablak nem kap rajzolási kérést). A `tools/desktop/kiad.sh` itt is fut, és az `asztali/pecel-moto.exe` programot készíti el (külön Visual C++ csomag nem kell hozzá: `desktop/.cargo/config.toml`). Linuxra itt nem lehet fordítani, nincs WSL. Node nincs. A Python-csomagok (numpy, shapely, Pillow és ami a térképsütéshez kell) a `.eszkoz/venv` mappában vannak, a térképsütés és a statisztikaoldal építése itt is megy.
- NEM próbált: igazi kontroller, teljes képernyő látható ablakban.
- KÖVETKEZŐ: az új térkép sebességének mérése a ThinkPad T14s-en (`feladat t14s_uj_terkep`; ezen a gépen 5,6 → 5,5 ms/kép, 12–21%-kal több háromszöggel), utána a térkép finomítása (lent).
- Kiadás minden változtatás után: `bash tools/desktop/kiad.sh`, átviteli csomag: `bash tools/koltozes/csomag.sh`.

Utána: térkép finomítása (távoli fenyők, (−7345,17) körüli szinteltérés), `docs/ARCHITECTURE.md` frissítése, végső jelentés magyarul (mi van kész, mi nincs, OSM és Microsoft, nem Google, források, licencek, becsült adatok, előállított hangok, valódi kontrollerrel nem próbáltam, a mappán kívüli könyvtárak).

## 5. Statisztika – „ugyanúgy folytassa”
A `statisztika.html` a `docs/naplo.jsonl` és a munkanaplók alapján készül, minden korábbi adat benne marad. Munka közben, folyamatosan:
```
. tools/env.sh
szakasz "2026-12-23 08:00" "cím" "min dolgozom"      # minden új munkaszakasz elején: az idővonal ebből és a képekből épül
dontes "miről kellett dönteni?" "mit választottam" "miért"   # a saját döntéseim, mindhárom rész kötelező
naplo döntés "…" te            # amit a felhasználó döntött el;  további fajták: javítás | teszt | művelet
hiba <azonosító> <nyitott|félkész|javítva> <te|én> "cím" "mi történt" "javítás vagy teendő" [kép,kép]
kep <fájl> <azonosító> "cím" "leírás" [előtte-kép azonosítója]
feladat <azonosító> <kész|félkész|hátra> "cím" "megjegyzés"
proba <azonosító> "teszt neve" "eredmény"     meres <azonosító> "motor" <0–100 mp> <végsebesség>     adat <azonosító> "mi" "mennyi"
statisztika                     # műveletek begyűjtése és az oldal újraépítése
```
- Ugyanazzal az azonosítóval újra kiadva a `hiba`, `feladat`, `kep`, `proba`, `meres` és `adat` frissül, nem duplázódik; üres "" mező a régi értéket hagyja meg. Meglévő azonosítók: `docs/naplo.jsonl`.
- Program: `tools/stat/stat.py` (naplózás, építés), `tools/stat/oldal.html` (sablon), `tools/stat/betu.py` (betű szűkítése). Ellenőrzés: `bt tools/stat/nezet.mjs 1280 .cache/shots/stat/d 1900`, `… 390 …`, `bt tools/stat/proba.mjs .cache/shots/stat`. Másolaton próbálni: `STAT_ROOT=<mappa>`.
- A saját döntések a „Döntések” részben és sárga rombusszal az idővonalon is megjelennek. A folytatás elején az első teendő: új `szakasz`, és a `vege.txt` szövegének átírása.
- Új `szakasz` lezárja az előzőt; a műveleteket az oldal magától számolja bele. A felhasználó kérése: „A statisztikában legyen majd idővonal és ha te döntöttél valamiről azt is írd le hogy miről”.
- **Napok külön:** a felhasználó kérdése alapján az új munkanap mindenhol külön látszik (diagram, „Naponta” táblázat, szakaszok, idővonal, döntések, tesztek, napló; a hibáknál és feladatoknál a javítás napja is). Ez magától működik, éjfél után hajnali 4-ig az előző naphoz számít. Az állapotváltás idejét (`vt`) a `hiba` és a `feladat` parancs írja be, ezért ne kézzel módosítsd a naplót.
- Az idővonal végén álló tábla szövege: `docs/statisztika/vege.txt` (munka közben írd át vagy ürítsd ki).
- A saját hibáimat ugyanígy, őszintén írni kell, és a folyamatról képeket is. Más forrásból származó fotó (1000ps, Mapillary) nem kerülhet az oldalra.
- Minden nagyobb lépés után és a nap végén `statisztika`, majd a kész oldalt SendUserFile-lal elküldeni.

## 6. Kistarcsa – koordináták (x, z)
Központ (−5872,−6164). HÉV: Zsófialiget (−5835,−6579), Kistarcsa (−6153,−6290), Kórház (−6959,−5544). Városháza (−6130,−6237), könyvtár (−6135,−6230), rendőrség (−6162,−6491), Csigaház (−6120,−6459), Egészségház (−6142,−6522), Oázis (−6114,−6394), posta (−6075,−6575), katolikus templom (−5477,−5788), református templom (−6302,−6238), Flór Ferenc Kórház (−6400,−5615), parkolója (−6748,−5623), Tanuszoda (−5842,−6357), sportközpont (−6116,−5724), Szekeres piac (−5751,−6529), üzletház (−6612,−5749) + parkoló (−6632,−5775), Spar (−6654,−5733), Coop (−6144,−6359), Lidl (−5527,−6663) + parkoló (−5578,−6714), OMV (−5646,−6686), McDonald's (−6913,−5384), gördeszkapark (−6071,−6461), parkok (−5884,−6407), (−5548,−5853), (−5849,−6196), (−5876,−6223), Illés Bálint tér (−5651,−5338), játszóterek (−6249,−5399), (−6493,−6535), (−5941,−6844), (−6879,−6075), (−6337,−4876), pályák (−5730,−6268), (−6093,−5738), (−6156,−5704).

## 7. Tesztek indítása
- Ablak nélküli próbák: `pecel-moto --proba kép.png …`, minden változata a `docs/ASZTALI.md` „Tudnivalók” részében; teljes versenyek kép nélkül: `examples/verseny`.
- Rust: mindig `bash tools/desktop.sh check|gyors|windows|linux`, a beállításokat a `tools/env.sh` adja.

## 8. A mappán kívül maradt dolgok (a tiltás előtt jöttek létre)
`~/.rustup` (742 MB), `~/.cache/motorozas-rust` (2,9 GB), `~/.cache/motorozas-venv` (1,1 GB), `~/.cache/motorozas-world` (58 MB), `~/.cache/motorozas-backup` (9 MB), a `~/.cargo/registry` csomagjai. A Rust-változat elkészültéig kellenek, utána törölhetők. A végső jelentésben felsorolni.
