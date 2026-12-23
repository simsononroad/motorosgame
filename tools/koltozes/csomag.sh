#!/bin/bash
# Átviteli csomag készítése: bash tools/koltozes/csomag.sh   -> atvitel/pecelmoto-<dátum>.tar.gz
# Kimarad, ami az új gépen újra előáll: node_modules, .eszkoz, fordítási és böngésző-gyorsítótár, régi mentések, próbaképek.
set -eo pipefail; cd "$(dirname "$0")/../.."; mkdir -p atvitel; N="$(basename "$(pwd)")"; F="atvitel/pecelmoto-$(date +%F).tar.gz"
L=(); for f in .cache/world/*.pkl .cache/world/*.npz .cache/world/*.png .cache/cars .cache/rider.raw .cache/routes.json .cache/arany .cache/kinyer; do [ -e "$f" ] && L+=("$N/$f"); done
for f in CLAUDE.md index.html jatek.mjs package.json package-lock.json tsconfig.json vite.config.js statisztika.html src public tools docs desktop asztali dist .claude; do [ -e "$f" ] && L+=("$N/$f"); done
tar -czf "$F.tmp" --exclude='__pycache__' --exclude='desktop/target' --exclude="$N/asztali/mentes" --exclude="$N/asztali/hiba.txt" -C .. "${L[@]}"; mv "$F.tmp" "$F"; (cd atvitel && sha256sum "$(basename "$F")" > "$(basename "$F").sha256"); ls -lh "$F"; tar -tzf "$F" | wc -l
