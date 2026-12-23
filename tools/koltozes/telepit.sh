#!/bin/bash
# Fejlesztői eszközök telepítése egy új gépre. Minden a projektmappán belülre kerül (.eszkoz, node_modules), rendszergazdai jog nem kell.
#   bash tools/koltozes/telepit.sh          web, térkép, böngészős tesztek (ez elég a folytatáshoz)
#   bash tools/koltozes/telepit.sh rust     az asztali változat fordításához: Rust, Windowsra fordító
#   bash tools/koltozes/telepit.sh blender  csak ha a motorok vagy autók modelljéhez kell nyúlni (kb. 1 GB)
#   bash tools/koltozes/telepit.sh ellenoriz
set -e; cd "$(dirname "$0")/../.."; export MOTO="$(pwd)"; E="$MOTO/.eszkoz"; mkdir -p "$E"
van() { command -v "$1" >/dev/null 2>&1; }
ellenoriz() { . tools/env.sh; echo; echo "Node:     $(node -v 2>/dev/null || echo HIÁNYZIK)"; echo "Csomagok: $([ -d node_modules/three ] && echo rendben || echo HIÁNYZIK)"; echo "Python:   $PY $("$PY" -c 'import numpy, shapely, PIL; print("rendben")' 2>/dev/null || echo 'numpy/shapely/pillow HIÁNYZIK')"; echo "Böngésző: ${MOTO_CHROME:-HIÁNYZIK}"; echo "Térkép:   $([ -f .cache/world/osm.pkl ] && echo rendben || echo 'HIÁNYZIK (.cache/world)')"; echo "Rust:     ${MOTO_RUST:-nincs (csak az asztali változathoz kell)}"; echo "Windows-fordító: ${MOTO_MINGW:-nincs (csak a Windows-os fordításhoz kell)}"; }
case "${1:-alap}" in
  alap)
    [ -d "$E/node/bin" ] && export PATH="$E/node/bin:$PATH"
    if ! van node || [ "$(node -p 'process.versions.node.split(".")[0]*100+ +process.versions.node.split(".")[1]')" -lt 2019 ]; then
      echo "Node 22 letöltése a .eszkoz mappába (nodejs.org)"; A=$(uname -m); [ "$A" = x86_64 ] && A=x64; [ "$A" = aarch64 ] && A=arm64
      F=$(curl -fsSL https://nodejs.org/dist/latest-v22.x/SHASUMS256.txt | grep "linux-$A.tar.xz"); N=$(echo "$F" | awk '{print $2}'); curl -fL -o "$E/$N" "https://nodejs.org/dist/latest-v22.x/$N"; (cd "$E" && echo "$F" | sha256sum -c -); mkdir -p "$E/node"; tar -xJf "$E/$N" -C "$E/node" --strip-components=1; rm "$E/$N"; export PATH="$E/node/bin:$PATH"
    fi
    npm ci --no-audit --no-fund
    python3 -m venv "$E/venv" 2>/dev/null || { echo "A python3-venv csomag hiányzik. Telepítsd a rendszer csomagkezelőjével, aztán futtasd újra ezt."; exit 1; }
    "$E/venv/bin/python" -m pip install -q -r tools/koltozes/python.txt
    PLAYWRIGHT_BROWSERS_PATH="$E/bongeszo" npx playwright-core install chromium
    ellenoriz ;;
  rust)
    # a rendszer Rustja is megfelel (1.88 vagy újabb); csak ha nincs, akkor töltünk le
    RV=$(rustc --version 2>/dev/null | sed 's/rustc 1\.\([0-9]*\).*/\1/'); if [ ! -d "$E/rustup" ] && [ ! -d "$HOME/.rustup" ] && [ "${RV:-0}" -lt 88 ]; then curl -fsSL https://sh.rustup.rs -o "$E/rustup.sh"; RUSTUP_HOME="$E/rustup" CARGO_HOME="$E/cargo-alap" sh "$E/rustup.sh" -y --no-modify-path --profile minimal; fi
    # hiányzó ALSA/udev fejlesztői csomag: hivatkozás a már telepített könyvtárra, rendszergazdai jog nélkül
    for q in alsa:libasound.so.2:asound libudev:libudev.so.1:udev; do IFS=: read -r n so l <<< "$q"; pkg-config --exists "$n" 2>/dev/null && continue; f=$(ls /usr/lib/*-linux-gnu/$so /usr/lib64/$so /usr/lib/$so 2>/dev/null | head -1); [ -n "$f" ] || { echo "Hiányzik: $so"; continue; }; mkdir -p "$E/lib/pkgconfig"; ln -sf "$f" "$E/lib/lib$l.so"; printf 'libdir=%s\nName: %s\nDescription: %s\nVersion: 1.2.14\nLibs: -L${libdir} -l%s\n' "$E/lib" "$n" "$n" "$l" > "$E/lib/pkgconfig/$n.pc"; done
    echo "Windowsra fordítani: bontsd ki az llvm-mingw csomagot (github.com/mstorsjo/llvm-mingw, ucrt, ubuntu x86_64) a .eszkoz/llvm-mingw mappába, és add hozzá a Rust x86_64-pc-windows-gnullvm célját."
    ellenoriz ;;
  blender) "$E/venv/bin/python" -m pip install bpy==5.3.1 ;;
  ellenoriz) ellenoriz ;;
  *) sed -n 2,7p "$0" ;;
esac
