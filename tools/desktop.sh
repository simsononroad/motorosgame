# Asztali változat fordítása:  bash tools/desktop.sh [check|linux|gyors|windows|test]   (minden kimenet a .cache mappában)
cd "$(dirname "$0")/.."; . tools/env.sh
[ -n "$MOTO_RUST" ] || { echo "Nincs Rust ezen a gépen: bash tools/koltozes/telepit.sh rust"; exit 1; }
export PATH="$MOTO_RUST:$PATH" RUSTUP_TOOLCHAIN=
R="$MOTO_MINGW"; H=--offline; [ -d "$CARGO_HOME/registry" ] || H=; cd desktop
case "${1:-linux}" in
  check) shift; cargo check $H --release "$@" ;;
  linux) shift; cargo build $H --release "$@" ;;
  gyors) shift; cargo build $H --profile gyors "$@" ;;
  test) shift; cargo run $H --release --bin arany -- "$@" ;;
  windows) shift; PATH="$R:$PATH" CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_LINKER="$R/x86_64-w64-mingw32-clang" RUSTFLAGS="-C target-feature=+crt-static" cargo build $H --release --target x86_64-pc-windows-gnullvm "$@" ;;
esac
