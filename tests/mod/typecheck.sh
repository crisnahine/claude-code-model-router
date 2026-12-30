#!/bin/sh
# Type-checks the mod and its tests against Claude Code's published mod API types.
# Everything it downloads goes to a temporary folder, so the working tree stays clean;
# --prefix keeps npm from installing into a parent folder that holds a package.json.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM  # dash runs the EXIT trap at no signal of its own
# TYPES_COMMIT=main checks against the newest published types instead of the pinned ones.
# The pin is the newest commit of the types file on 2026-12-30, with Claude Code 2.1.358 as the supported version.
TYPES_COMMIT=${TYPES_COMMIT:-e266afdac4b15ab80d02fbb97deb1622a41f1656}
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
# The settings hooks run on Node.js 18.0 too, and nothing above sees a call to an API it lacks, or an option it passes over. Its types get a folder of
# their own: they refer to `node`, which would bring in the newer ones beside them. A later TypeScript doesn't take their Buffer for an array of bytes.
npm install --ignore-scripts --prefix "$work/node18" --no-save --no-package-lock --no-audit --no-fund typescript@5.6.3 @types/node@18.0.6 >/dev/null
echo "declare const performance: import('node:perf_hooks').Performance // which they leave out" > "$work/node18/globals.d.ts"
cat > "$work/tsconfig.node18.json" <<EOF
{
  "extends": "$here/tsconfig.json",
  "compilerOptions": { "typeRoots": ["$work/node18/node_modules/@types"] },
  "files": ["$work/node18/globals.d.ts"],
  "include": ["$here/../../plugins/model-router/classic/*.ts"]
}
EOF
"$work/node_modules/.bin/tsc" -p "$work/tsconfig.json"
"$work/node18/node_modules/.bin/tsc" -p "$work/tsconfig.node18.json"
