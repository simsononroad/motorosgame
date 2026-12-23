# Asztali kiadás: bash tools/desktop/kiad.sh   -> asztali/ (pecel-moto Linuxra, pecel-moto.exe Windowsra, közös adat/)
set -e -o pipefail; cd "$(dirname "$0")/../.."; . tools/env.sh; O=asztali; mkdir -p $O/adat
bash tools/desktop.sh linux --bin pecel-moto 2>&1 | grep -E "^error|Finished"; cp "$CARGO_TARGET_DIR/release/pecel-moto" $O/
if [ -d "$MOTO_MINGW" ]; then bash tools/desktop.sh windows --bin pecel-moto 2>&1 | grep -E "^error|Finished"; cp "$CARGO_TARGET_DIR/x86_64-pc-windows-gnullvm/release/pecel-moto.exe" $O/; else echo "Windowsos fordító nincs, az .exe marad a régi"; fi
for d in world bikes rider sky tex fonts cars audio; do [ -d public/$d ] && rsync -a --delete public/$d/ $O/adat/$d/; done; rsync -a --delete desktop/adat/motor/ $O/adat/motor/; du -sh $O; ls -la $O
