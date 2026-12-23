# A játék fordítása:  bash tools/desktop.sh [check|gyors|windows|linux]   (minden kimenet a .cache mappában)
#   Windowson (Git Bash) a gép saját Rustja fordít Windowsra; Linuxon Linuxra, és ha van llvm-mingw, Windowsra is.
cd "$(dirname "$0")/.."; . tools/env.sh
[ -n "$MOTO_RUST" ] || { echo "Nincs Rust ezen a gépen: bash tools/koltozes/telepit.sh rust"; exit 1; }
export PATH="$MOTO_RUST:$PATH" RUSTUP_TOOLCHAIN=
case "$(uname -s)" in MINGW*|MSYS*) GEP=windows ;; *) GEP=linux ;; esac
R="$MOTO_MINGW"; H=--offline; [ -d "$CARGO_HOME/registry" ] || H=; cd desktop; M="${1:-$GEP}"; shift
case "$M" in
  check) cargo check $H --release "$@" ;;
  gyors) cargo build $H --profile gyors "$@" ;;
  "$GEP") cargo build $H --release "$@" ;;
  windows) PATH="$R:$PATH" CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_LINKER="$R/x86_64-w64-mingw32-clang" RUSTFLAGS="-C target-feature=+crt-static" cargo build $H --release --target x86_64-pc-windows-gnullvm "$@" ;;
  linux) echo "Windowson nem készíthető linuxos program. A GitHub mindkettőt elkészíti: .github/workflows/jatek.yml"; exit 1 ;;
  *) sed -n 1,2p ../tools/desktop.sh; exit 1 ;;
esac
