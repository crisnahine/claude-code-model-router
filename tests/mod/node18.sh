#!/bin/sh
# Runs the tests of the settings hooks, and of the core they share with the mod, on the Node.js that is on PATH, which can be 18.0.0: it neither strips types nor
# finds a test by itself. They run as plain JavaScript in a copy, in a temporary folder with esbuild.
set -eu
root=$(cd "$(dirname "$0")/../.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM  # dash runs the EXIT trap at no signal of its own
npm install --ignore-scripts --prefix "$work" --no-save --no-package-lock --no-audit --no-fund esbuild@0.28.2 >/dev/null
mkdir "$work/repo"
cp -R "$root/plugins" "$root/tests" "$work/repo"
cd "$work/repo"
find plugins/model-router/classic plugins/model-router/hooks tests/mod -name '*.ts' -exec "$work/node_modules/.bin/esbuild" --platform=node --format=esm --target=node18 \
  --charset=utf8 '--tsconfig-raw={ }' --log-level=warning --outdir=. --outbase=. --out-extension:.js=.mjs {} +
echo "Node.js $(node --version)"
failed=0
# The mod runs inside Claude Code and needs no Node.js, so its tests stay out. So do those that weigh thousands of random cases, for minutes: what Node.js itself
# must have for them, the type check sees.
for test in $(grep -LE "hooks/(mod|view)|import \{.*\b(play|random)\b.*\} from" tests/mod/*.test.ts); do
  if node --no-warnings --experimental-loader ./tests/mod/node18.mjs "${test%.ts}.mjs" >"$work/said" 2>&1 && grep -q '^ok ' "$work/said"; then
    echo "PASS $test ($(grep -c '^ok ' "$work/said"))"
  else
    failed=1
    echo "FAIL $test"
    cat "$work/said"
  fi
done
exit $failed
