#!/bin/bash
# Akadálypróba öt motorral és két további mérettel, párhuzamosan: tools/test/obsall.sh
node tools/test/bundle.mjs tools/test/obsim.ts "$PWD/.cache/obsim.mjs" || exit 1
for b in ${BIKES:-varadero125 transalp nx500 r7 s1000rr}; do node .cache/obsim.mjs $b '*' ${1:-8} 0 $2 > .cache/tmp/ob_$b.txt 2>&1 & done
for k in 0.8 1.4; do node .cache/obsim.mjs r7,varadero125 '*' 4 $k $2 > .cache/tmp/obk_$k.txt 2>&1 & done
wait; for f in .cache/tmp/ob_*.txt .cache/tmp/obk_0.8.txt .cache/tmp/obk_1.4.txt; do echo "== $f"; grep -v "8/8" $f | head -40; done
