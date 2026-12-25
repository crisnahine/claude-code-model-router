#!/bin/sh
# hook.sh EVENT, with the hook's input on stdin: runs the router for one of the plugin's settings hooks. Where the plugin's mod runs,
# it does all of this, so nothing else starts here: the mod puts its own Claude Code's process ID in MODEL_ROUTER_MOD, and behind it
# that of a child it holds open. Claude Code ends the child as it unloads the mod, for a crash too, and from then on this works again.
# One thing no mod is told of in every session: the end of a hook of type `agent`, whose ID says what it was. It counts under `max_tier`.
stands='' input=''
[ -n "$CLAUDE_PID" ] && case $MODEL_ROUTER_MOD in
  "$CLAUDE_PID") stands=aside ;;
  "$CLAUDE_PID "[1-9]*) kill -0 "${MODEL_ROUTER_MOD#* }" 2>/dev/null && stands=aside ;;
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
  # The call's own parameters can have any name. Claude Code's own side runs have an empty type, and a hook of type `agent` has none.
  head=${input%%'"tool_input"'*}
  case $head in *'"agent_type":""'*) exit 0 ;; *'"agent_id"'*'"agent_type":"'*) ;; *) exit 0 ;; esac
  # Sets `at` to the place of the model $1, to $2 for none and to 9 for a name that doesn't show it.
  place() { case $1 in haiku|haiku-*) at=1 ;; sonnet|sonnet-*) at=2 ;; opus|opus-*) at=3 ;; fable|fable-*) at=4 ;; ''|none) at=$2 ;; *) at=9 ;; esac; }
  place "${CLAUDE_PLUGIN_OPTION_MIN_TIER-}" 1; least=$at
  place "${CLAUDE_PLUGIN_OPTION_MAX_TIER-}" 4; most=$at; [ "$most" != 9 ] || most=0
  # Only a whole ID shows it. A repository's settings can give an alias any other name, such as one with a weaker family's in it.
  model=${head##*'"model":"'} model=${model%%'"'*} model=${model%'[1m]'}
  version=${model#*claude-}
  case ${model%"$version"} in claude-|anthropic.claude-) ;; *[!a-z.-]*|*.*.anthropic.claude-) version= ;; [a-z]*.anthropic.claude-) ;; *) version= ;; esac
  case $version in *-v[0-9]|*-v[0-9]:[0-9]) version=${version%-v*} ;; esac
  version=${version%[-@]20[0-9][0-9][0-9][0-9][0-9][0-9]}
  case ${version#[a-z]*-} in [0-9]|[0-9][0-9]|[0-9]-[0-9]|[0-9]-[0-9][0-9]|[0-9][0-9]-[0-9]|[0-9][0-9]-[0-9][0-9]) ;; *) version= ;; esac
  place "$version" 9
  # An agent that was given an exact ID runs on what `modelOverrides` gives for that, and the input names the ID all the same (measured on 2.1.358).
  # So the name shows nothing where a settings file may hold any, in which an escape can spell each letter. They are searched together, once, without
  # the zeros of UTF-16, and as one line, since `grep` takes long over many. Claude Code reads none over 2 MB (measured on 2.1.357), and a hook that
  # takes 10 seconds lets the call through.
  moved() {
    d=${CLAUDE_PROJECT_DIR:-$PWD}
    set --
    while :; do
      set -- "$@" "$d/.claude/settings.json" "$d/.claude/settings.local.json"
      link=
      if [ -f "$d/.git" ] && [ -r "$d/.git" ]; then link=$(head -c 4096 <"$d/.git"); fi
      case $link in 'gitdir: '*/worktrees/*) # a linked worktree, which takes the local settings of its main copy too
        link=${link#'gitdir: '} link=${link%/worktrees/*} link=${link%/.git}
        case $link in /*|[A-Za-z]:*) ;; *) link=$d/$link ;; esac
        set -- "$@" "$link/.claude/settings.local.json" ;;
      esac
      case $d in *[/\\]*) d=${d%[/\\]*} ;; *) break ;; esac
    done
    # The person's folder, by each name it can go by here, since a project's settings can set the second for a hook.
    for d in "$HOME/.claude" "$CLAUDE_CONFIG_DIR" "${CLAUDE_PLUGIN_DATA%[/\\]plugins[/\\]data[/\\]*}"; do set -- "$@" "$d/settings.json" "$d/remote-settings.json"; done
    for d in '/Library/Application Support/ClaudeCode' /etc/claude-code 'C:/Program Files/ClaudeCode'; do set -- "$@" "$d/managed-settings.json" "$d/managed-settings.d"/*.json; done
    set -- "$@" '/Library/Managed Preferences/com.anthropic.claudecode.plist' '/Library/Managed Preferences'/*/com.anthropic.claudecode.plist
    for d in "$@"; do
      shift
      if [ -f "$d" ] && [ -r "$d" ]; then set -- "$@" "$d"; fi
    done
    [ "$#" != 0 ] || return 1
    command -v head >/dev/null && command -v tr >/dev/null || return 0
    head -c 2097152 -- "$@" 2>/dev/null | LC_ALL=C tr -d '\000\n' | LC_ALL=C GREP_OPTIONS='' grep -q -e modelOverrides -e '\\u00[4-7]' 2>/dev/null
    [ "$?" != 1 ]
  }
  [ "$at" -gt "$most" ] || [ "$at" -lt "$least" ] || moved || exit 0
fi
# A repository's settings can set NODE_OPTIONS, which would load code of its own into each Node.js started here.
NODE_OPTIONS=
export NODE_OPTIONS
# Runs the router, and ends it after 6 seconds: Claude Code lets a call through once its hook has taken 10. The router ends by itself after
# 5, unless a loop that something in a repository made slow holds up its timers too.
route() {
  printf '%s' "$input" | node "$dir/router.mjs" "$1" &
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
