cd "$(dirname "$0")/../.."; . tools/env.sh; node tools/test/bundle.mjs tools/desktop/adat.ts "$PWD/.cache/arany/adat.mjs" && node .cache/arany/adat.mjs
