#!/bin/bash
# teljes térképsütés a megadott lépéstől:  bash tools/world/sut.sh [roads|surf_a|squares|extras|surf_b]
cd "$(dirname "$0")/../.." && . tools/env.sh; L="roads junctions surf_a squares extras surf_b"; [ "$1" ] && L="${L#*${L%%$1*}}"; L="${1:+$1 ${L#*$1}}"; [ "$1" ] || L="roads junctions surf_a squares extras surf_b"
set -o pipefail; for s in $L; do echo "== $s"; $PY -W ignore tools/world/$s.py 2>&1 | tail -4 || exit 1; done
