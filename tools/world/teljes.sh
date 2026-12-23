#!/bin/bash
# teljes térképsütés a nyers adatokból, üres gyorsítótárral is (kb. 15 perc):  bash tools/world/teljes.sh
#   A valódi alaprajzok beépítése a kész útfelületet nézi (ház ne álljon az úton), az utak sarkai pedig a házakat, ezért a házak két körben készülnek.
#   Próbasütés, amely a játék térképéhez nem nyúl:  MOTO_OUT="$PWD/.cache/proba/ki" MOTO_CACHE="$PWD/.cache/proba" bash tools/world/teljes.sh
cd "$(dirname "$0")/../.." && . tools/env.sh; mkdir -p .cache/tmp; T=$SECONDS
lep() { local t=$SECONDS; $PY -W ignore tools/world/$1.py "${@:2}" > .cache/tmp/sut-$1.txt 2>&1 || { echo "HIBA: $1"; tail -15 .cache/tmp/sut-$1.txt; exit 1; }; echo "== $1 ${*:2} ($((SECONDS - t)) mp): $(tail -1 .cache/tmp/sut-$1.txt | cut -c1-200)"; }
lep areas; lep roads; lep junctions; lep buildings --osm; lep surf_a; lep squares; lep buildings; lep surf_a; lep squares; lep extras; lep surf_b; echo "összesen $((SECONDS - T)) mp"
