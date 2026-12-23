# Kiadás: bash tools/desktop/kiad.sh   -> asztali/ (pecel-moto.exe Windowsra, pecel-moto Linuxra, közös adat/)
#   Arra a rendszerre fordít, amelyen fut. A két programot együtt a GitHub készíti el: .github/workflows/jatek.yml
#   bash tools/desktop/kiad.sh adat   csak az adatokat másolja ki, fordítás nélkül
set -e -o pipefail; cd "$(dirname "$0")/../.."; . tools/env.sh; O=asztali; mkdir -p $O/adat
fordit() { bash tools/desktop.sh "$1" --bin pecel-moto > .cache/tmp/kiad-$1.txt 2>&1 || { tail -40 .cache/tmp/kiad-$1.txt; exit 1; }; grep Finished .cache/tmp/kiad-$1.txt; }
if [ "$1" != adat ]; then
  case "$(uname -s)" in
    MINGW*|MSYS*) fordit windows; cp "$CARGO_TARGET_DIR/release/pecel-moto.exe" $O/pecel-moto.exe ;;
    *) fordit linux; cp "$CARGO_TARGET_DIR/release/pecel-moto" $O/pecel-moto
       if [ -d "$MOTO_MINGW" ]; then fordit windows; cp "$CARGO_TARGET_DIR/x86_64-pc-windows-gnullvm/release/pecel-moto.exe" $O/; else echo "Windowsos fordító nincs, az .exe marad a régi"; fi ;;
  esac
fi
# az adatmásolat mindig teljes: ami a forrásból eltűnt, itt se maradjon meg (a játékos mentése, az asztali/mentes, érintetlen)
for d in world bikes rider sky tex fonts cars audio; do rm -rf "$O/adat/$d"; cp -r "public/$d" "$O/adat/$d"; done; rm -rf "$O/adat/motor"; cp -r desktop/adat/motor "$O/adat/motor"; du -sh $O; ls -la $O
