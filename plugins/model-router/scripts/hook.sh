#!/bin/sh
# hook.sh EVENT, with the hook's input on stdin: runs the router for one of the plugin's settings hooks. Where the plugin's mod runs,
# it does all of this, so nothing else starts here: the mod puts its own Claude Code's process ID in MODEL_ROUTER_MOD, and behind it
# that of a child it holds open. Claude Code ends the child as it unloads the mod, for a crash too, and from then on this works again.
# One thing no mod is told of in every session: the end of a hook of type `agent`, whose ID says what it was. It counts under `max_tier`.
stands='' input=''
[ -n "$CLAUDE_PID" ] && case $MODEL_ROUTER_MOD in
  "$CLAUDE_PID") stands=aside ;;
  "$CLAUDE_PID "*) kill -0 "${MODEL_ROUTER_MOD##* }" 2>/dev/null && stands=aside ;;
esac
if [ "$stands" ]; then
  case $1-${CLAUDE_PLUGIN_OPTION_MAX_TIER:-none} in stopped-none) exit 0 ;; stopped-*) input=$(cat) ;; esac
  case $input in *'"agent_id":"hook-agent-'*) ;; *) exit 0 ;; esac
fi
dir=${0%/*}
[ -n "$input" ] || input=$(cat)
# `step` comes before each tool call where the person set a limit, which the hook's own command looks at first. Most need no more than this: they
# are the main conversation's, or of an agent whose model shows by its name that it is inside. The input names the model of the agent's last
# request ahead of the call. A quote inside a text has a backslash before it there.
if [ "$1" = step ]; then
  case $input in *'"agent_type":""'*) exit 0 ;; *'"agent_id"'*) ;; *) exit 0 ;; esac # Claude Code's own side runs have no type
  # Sets `at` to the place of the model $1, to $2 for none and to 9 for a name that doesn't show it.
  place() { case $1 in $3haiku*) at=1 ;; $3sonnet*) at=2 ;; $3opus*) at=3 ;; $3fable*) at=4 ;; ''|none) at=$2 ;; *) at=9 ;; esac; }
  place "${CLAUDE_PLUGIN_OPTION_MIN_TIER-}" 1; least=$at
  place "${CLAUDE_PLUGIN_OPTION_MAX_TIER-}" 4; most=$at; [ "$most" != 9 ] || most=0
  model=${input%%'"tool_input"'*} model=${model##*'"model":"'}
  place "${model%%'"'*}" 9 '*claude-'
  [ "$at" -gt "$most" ] || [ "$at" -lt "$least" ] || exit 0
fi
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
# The next tool call asks again, so one that a Node.js new enough didn't answer in time stops nobody: guard.sh knows less of what may stay.
[ "$1$why" != stepfailed ] || ! node -e 'process.exit(parseInt(process.versions.node) < 18 ? 1 : 0)' 2>/dev/null || exit 0
# The other events have no limit to hold and nothing to say.
case $1 in prompt|agent|skill|command|step) printf '%s' "$input" | sh "$dir/guard.sh" "$1" "$why" ;; esac
