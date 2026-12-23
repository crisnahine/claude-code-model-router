#!/bin/sh
# Type-checks the mod and its tests against Claude Code's published mod API types.
# Everything it downloads goes to a temporary folder, so the working tree stays clean;
# --prefix keeps npm from installing into a parent folder that holds a package.json.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
# TYPES_COMMIT=main checks against the newest published types instead of the pinned ones.
TYPES_COMMIT=${TYPES_COMMIT:-c0b4966359f4063b7c3fbf190e8fa3aa31c10c60}
curl -fsSL -o "$work/claude-code.d.ts" \
  "https://raw.githubusercontent.com/anthropics/claude-code/$TYPES_COMMIT/mods/types/claude-code.d.ts"
npm install --ignore-scripts --prefix "$work" --no-save --no-package-lock --no-audit --no-fund typescript@7.1.2 @types/node@22.20.8 >/dev/null
cat > "$work/tsconfig.json" <<EOF
{
  "extends": "$here/tsconfig.json",
  "compilerOptions": { "typeRoots": ["$work/node_modules/@types"] },
  "files": ["$work/claude-code.d.ts", "$here/../../plugins/model-router/types/index.d.ts"],
  "include": ["$here/../../plugins/model-router/hooks/**/*.ts", "$here/../../plugins/model-router/classic/*.ts", "$here/*.ts"]
}
EOF
"$work/node_modules/.bin/tsc" -p "$work/tsconfig.json"
