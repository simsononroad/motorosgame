# Minden ideiglenes fájl és gyorsítótár a projektmappán belül marad. Használat:  . tools/env.sh
export MOTO="$(pwd)"
export TMPDIR="$MOTO/.cache/tmp" TMP="$MOTO/.cache/tmp" TEMP="$MOTO/.cache/tmp"
export XDG_CACHE_HOME="$MOTO/.cache/xdg" MESA_SHADER_CACHE_DIR="$MOTO/.cache/xdg" PYTHONPYCACHEPREFIX="$MOTO/.cache/pyc"
export MOTO_CACHE="$MOTO/.cache/world"; mkdir -p "$TMPDIR" "$MOTO_CACHE"
# eszközök keresése: előbb a projektmappa .eszkoz mappája (tools/koltozes/telepit.sh tölti fel), aztán a felhasználói mappa, végül a rendszer
_elso() { for _f in "$@"; do [ -x "$_f" ] && { printf '%s' "$_f"; return; }; done; }
_talal() { find "$@" 2>/dev/null | sort | tail -1; }
[ -d "$MOTO/.eszkoz/node/bin" ] && export PATH="$MOTO/.eszkoz/node/bin:$PATH"
export PYTHONUTF8=1 PY="$(_elso "$MOTO/.eszkoz/venv/bin/python" "$MOTO/.eszkoz/venv/Scripts/python.exe" "$HOME/.cache/motorozas-venv/bin/python" "$(command -v python3)")"
export MOTO_CHROME="${MOTO_CHROME:-$(_elso "$(_talal "$MOTO/.eszkoz/bongeszo" "$HOME/.cache/ms-playwright" -maxdepth 3 -name chrome -path '*chromium-*')" "$(command -v google-chrome)" "$(command -v chromium)" "$(command -v brave-browser)")}"
export MOTO_RUST="$(_talal "$MOTO/.eszkoz/rustup/toolchains" "$HOME/.rustup/toolchains" -maxdepth 2 -name bin -path '*stable-*')" MOTO_MINGW="$(_talal "$MOTO/.eszkoz/llvm-mingw" "$HOME/.cache/motorozas-rust/llvm-mingw" -maxdepth 1 -name bin)"
# ha nincs külön telepített Rust, a rendszeré is jó; a hiányzó ALSA/udev fejlesztői csomagot a .eszkoz/lib hivatkozásai pótolják
[ -z "$MOTO_RUST" ] && command -v cargo >/dev/null 2>&1 && export MOTO_RUST="$(dirname "$(command -v cargo)")"
[ -d "$MOTO/.eszkoz/lib/pkgconfig" ] && export PKG_CONFIG_PATH="$MOTO/.eszkoz/lib/pkgconfig" LIBRARY_PATH="$MOTO/.eszkoz/lib"
export CARGO_HOME="$MOTO/.cache/cargo" CARGO_TARGET_DIR="$MOTO/.cache/target" WINEPREFIX="$MOTO/.cache/wine"
renice -n 10 -p $$ >/dev/null 2>&1 || true
# munkanapló és statisztikaoldal (leírás: tools/stat/stat.py, docs/FOLYTATAS.md 5. pont)
for _p in naplo dontes szakasz hiba kep feladat proba meres adat; do eval "$_p() { \"\$PY\" tools/stat/stat.py $_p \"\$@\"; }"; done
statisztika() { "$PY" tools/stat/stat.py epit; }
# a statisztikaoldal próbája böngészőben:  bt tools/stat/nezet.mjs …   (a Chromium foglalatának útvonala legfeljebb 108 karakter lehet, ezért rövid hivatkozás mutat a projekt .cache/tmp mappájára)
bt() { env TMPDIR=/proc/self/cwd/.cache/tmp TMP=/proc/self/cwd/.cache/tmp TEMP=/proc/self/cwd/.cache/tmp node "$@"; }
