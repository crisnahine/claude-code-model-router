#!/bin/sh
# hook.sh EVENT, with the hook's input on stdin: runs the router for one of the plugin's settings hooks. Where the plugin's mod runs,
# it does all of this, so nothing else starts here: the mod puts its own Claude Code's process ID in MODEL_ROUTER_MOD.
[ -n "$CLAUDE_PID" ] && [ "$MODEL_ROUTER_MOD" = "$CLAUDE_PID" ] && exit 0
dir=${0%/*}
input=$(cat)
why=missing
if command -v node >/dev/null 2>&1; then
  why=failed
  # A repository's settings can set NODE_OPTIONS, which would load code of its own here.
  if out=$(printf '%s' "$input" | NODE_OPTIONS='' node "$dir/router.mjs" "$1"); then
    [ -z "$out" ] || printf '%s\n' "$out"
    exit 0
  fi
fi
printf '%s' "$input" | sh "$dir/guard.sh" "$1" "$why"
