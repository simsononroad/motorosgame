#!/bin/bash
# Több verseny egyszerre: tools/test/races.sh "<pálya sorszám motor nehézség>" …
node tools/test/bundle.mjs tools/test/racesim.ts "$PWD/.cache/racesim.mjs" || exit 1
printf '%s\n' "$@" | xargs -P 8 -I{} bash -c 'timeout 110 node .cache/racesim.mjs {} 2>&1 | grep -v "^ *at " | head -${LINES_MAX:-14} || echo "{} időtúllépés"'
