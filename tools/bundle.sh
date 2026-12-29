#!/bin/sh
# Builds plugins/model-router/scripts/router.mjs, the plain JavaScript that the settings hooks run, from classic. With --check it
# writes nothing and fails where the committed file isn't what the source builds to. esbuild goes to a temporary folder.
set -eu
case $* in ""|--check) ;; *) echo "usage: sh tools/bundle.sh [--check]" >&2; exit 2 ;; esac
root=$(cd "$(dirname "$0")/.." && pwd)
plugin=$root/plugins/model-router
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM  # dash runs the EXIT trap at no signal of its own
npm install --ignore-scripts --prefix "$work" --no-save --no-package-lock --no-audit --no-fund esbuild@0.28.2 >/dev/null
# From the plugin's folder, so the paths in the comments are the same on every machine. Its tsconfig.json extends a file that isn't in
# the repository, so esbuild goes without.
(cd "$plugin" && "$work/node_modules/.bin/esbuild" classic/main.ts --bundle --platform=node --format=esm --target=node18 --charset=utf8 \
  --tsconfig-raw='{}' --log-level=warning --outfile="$work/router.mjs" --banner:js='// Built from classic by tools/bundle.sh. Change the source there and build it again.')
if [ "${1-}" = --check ]; then
  cmp -s "$work/router.mjs" "$plugin/scripts/router.mjs" || { echo "scripts/router.mjs isn't what classic builds to: run sh tools/bundle.sh"; exit 1; }
  echo "scripts/router.mjs is up to date"
else
  cp "$work/router.mjs" "$plugin/scripts/router.mjs"
  echo "scripts/router.mjs: $(wc -c <"$plugin/scripts/router.mjs" | tr -d ' ') bytes"
fi
