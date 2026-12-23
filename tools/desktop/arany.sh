# arany teszt: bash tools/desktop/arany.sh <szám>     mind a hat, hármasával párhuzamosan: bash tools/desktop/arany.sh mind
# eltérésnél vagy fordítási hibánál a kilépési kód nem 0
cd "$(dirname "$0")/../.."; . tools/env.sh
if [ "$1" = mind ]; then
  O=.cache/tmp; seq 1 6 | xargs -P3 -I{} bash -c 'bash tools/desktop/arany.sh {} > '$O'/arany{}.txt 2>&1; echo $? > '$O'/arany{}.kod'; h=0
  for i in 1 2 3 4 5 6; do k=$(cat $O/arany$i.kod); echo "arany $i: $(grep -c '^✓' $O/arany$i.txt) rendben, $(grep -c '^✗' $O/arany$i.txt) hibás, kód $k"; [ "$k" = 0 ] || { h=1; grep -B4 '^✗\|^error\|panicked' $O/arany$i.txt | head -20; }; done; exit $h
fi
K=.cache/tmp/arany-ki$1.txt
node tools/test/bundle.mjs tools/desktop/arany$1.ts "$PWD/.cache/arany/a$1.mjs" && node .cache/arany/a$1.mjs && bash tools/desktop.sh test $1 > $K 2>&1; k=$?
[ -f $K ] && grep -vE "winresource|^ *\||^ *=|help:|^$|Finished|Compiling|Running|^warning: (.pecel|unused dep)|Cargo.toml" $K; [ $k = 0 ] && grep -q '^✓' $K && ! grep -q '^✗' $K
