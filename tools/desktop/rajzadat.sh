cd "$(dirname "$0")/../.."; . tools/env.sh; node tools/test/bundle.mjs tools/desktop/rajzadat.ts "$PWD/.cache/arany/rajzadat.mjs" && node .cache/arany/rajzadat.mjs
