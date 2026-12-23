#!/bin/sh
# hook.sh EVENT, with the hook's input on stdin: runs the router for one of the plugin's settings hooks. Where the plugin's mod runs,
# it does all of this, so nothing else starts here: the mod puts its own Claude Code's process ID in MODEL_ROUTER_MOD, and behind it
# that of a child it holds open. Claude Code ends the child as it unloads the mod, for a crash too, and from then on this works again.
[ -n "$CLAUDE_PID" ] && case $MODEL_ROUTER_MOD in
  "$CLAUDE_PID") exit 0 ;;
  "$CLAUDE_PID "*) kill -0 "${MODEL_ROUTER_MOD##* }" 2>/dev/null && exit 0 ;;
esac
dir=${0%/*}
input=$(cat)
# Runs the router, and ends it after 6 seconds: Claude Code lets a call through once its hook has taken 10. The router ends by itself after
# 5, unless a loop that something in a repository made slow holds up its timers too.
route() {
  # A repository's settings can set NODE_OPTIONS, which would load code of its own here.
  printf '%s' "$input" | NODE_OPTIONS='' node "$dir/router.mjs" "$1" &
  router=$!
  (
    trap 'kill "$!"; exit' TERM
    for _ in 1 2 3 4 5 6; do sleep 1 & wait "$!" || exit; done
    # Where `node` is a script that waits for the real one, that one goes first: it would live on and hold the answer's pipe open.
    pkill -9 -P "$router"
    kill -9 "$router"
  ) >/dev/null 2>&1 &
  wait "$router" 2>/dev/null
  code=$?
  kill "$!" 2>/dev/null
  [ "$code" -lt 128 ] || echo 'Model Router: Node.js was stopped before it answered, as it is after 6 seconds' >&2
  return "$code"
}
why=missing
if command -v node >/dev/null 2>&1; then
  why=failed
  if out=$(route "$1"); then
    [ -z "$out" ] || printf '%s\n' "$out"
    exit 0
  fi
fi
# The other events have no limit to hold and nothing to say.
case $1 in prompt|agent|skill|command) printf '%s' "$input" | sh "$dir/guard.sh" "$1" "$why" ;; esac
