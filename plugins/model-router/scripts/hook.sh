#!/bin/sh
# hook.sh EVENT [SHELL], with the hook's input on stdin: runs the router for one of the plugin's settings hooks. Where the plugin's mod runs,
# it does all of this, so nothing else starts here: the mod puts its own Claude Code's process ID in MODEL_ROUTER_MOD, and behind it
# that of a child it holds open. Claude Code ends the child as it unloads the mod, for a crash too, and from then on this works again.
# One thing no mod is told of in every session: the end of a hook of type `agent`, whose ID says what it was. It counts under `max_tier`.
# macOS can have zsh as its `sh` (`man sh`), which keeps the word `end` for itself and never ends some of the processes below. bash is there too, and SHELL
# says that this is it: a project's settings can set the variable of each shell's version, and no argument.
[ -z "$ZSH_VERSION" ] || [ "$2" ] || [ ! -x /bin/bash ] || exec /bin/bash "$0" "$1" /bin/bash
stands='' input='' mark='' marked='' job=''
[ -n "$CLAUDE_PID" ] && case $MODEL_ROUTER_MOD in
  "$CLAUDE_PID") stands=aside ;;
  "$CLAUDE_PID "[1-9]*) kill -0 "${MODEL_ROUTER_MOD#* }" 2>/dev/null && stands=aside ;;
esac
if [ "$stands" ]; then
  case $1-${CLAUDE_PLUGIN_OPTION_MAX_TIER:-none} in stopped-none) exit 0 ;; stopped-*) input=$(cat) ;; esac
  case $input in *'"agent_id":"hook-agent-'*) ;; *) exit 0 ;; esac
fi
dir=${0%/*}
# The key of the call's own parameters. What stands before it says who calls. An agent can be named `tool_input` too, but no value has a colon behind it.
call='"tool_input":'
stop() { printf '%s\n' '{"continue":false,"stopReason":"'"$1"'","hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"'"$1"'"}}'; }
# A shell that the system lets start no more processes ends with an error, which would let an agent go on that nothing was asked about. It can still
# read and write by itself. There bash can give the next command the status of an earlier child, so this asks none for it before it has answered.
ended() {
  case $?-$BASHPID in 0-*) return 0 ;; *-"$self") ;; *) return 0 ;; esac
  kill -9 "$job" 2>/dev/null || :
  case $input in '') read -r input || : ;; esac
  case ${input%%"$call"*} in *'"agent_type":""'*) ;; *'"agent_id"'*'"agent_type":"'*)
    stop "Model Router: its check ended early, as it does where the system starts no more processes, so nothing shows that this agent runs inside the max_tier the user set. It was stopped before its next tool call and its work isn't done. Try once more." ;;
  esac
  exit 0
}
case $1-${CLAUDE_PLUGIN_OPTION_MAX_TIER:-none} in step-none|step-fable) ;; step-*)
  # In bash a child that is ended before it begins runs this too, and BASHPID tells it. In any other shell it stays as it is.
  self=$BASHPID
  trap ended EXIT ;;
esac
[ -n "$input" ] || input=$(cat)
# Sets `main` to the main copy of the linked worktree $1 by the text $2 of its `.git` file, and to nothing for any other. Answers 1 for a text that Git
# writes for none: Claude Code trims it and tidies its path (measured on 2.1.358), and this can't. guard.sh and hook.sh have the same lines.
main_of() {
  main='' link=${2#'gitdir: '} from=$1/
  [ "$link" != "$2" ] && [ "${#link}" -lt 1000 ] || return 1
  case $link in *//*|[!A-Za-z0-9/._]*) return 1 ;; /*) from='' ;; [A-Za-z]:/*) [ ! -e "$1/${link%%/*}" ] || return 1; from='' ;; esac
  while case $link in ../*) ;; *) false ;; esac; do link=${link#../} from=$from../; done
  tree=/$link tree=${tree##*/worktrees/}
  case $link in *\\*|*/|*/.|*/.[!A-Za-z0-9_-]*) return 1 ;; */*) ;; *) case $1/ in */worktrees[/\\]*) return 1 ;; esac ;; esac
  case $tree in "/$link") ;; */[!A-Za-z0-9_.-]*) return 1 ;; */*) ;; *) main=$from${link%"worktrees/$tree"} main=${main%/} main=${main%/.git} ;; esac
}
# `step` comes before each tool call where the person set a limit, which the hook's own command looks at first. Most need no more than this: they
# are the main conversation's, or of an agent whose model shows by its name that it is inside. The input names the model of the agent's last
# request ahead of the call. A quote inside a text has a backslash before it there.
if [ "$1" = step ]; then
  # The call's own parameters can have any name. Claude Code's own side runs have an empty type, and a hook of type `agent` has none.
  head=${input%%"$call"*}
  case $head in *'"agent_type":""'*) exit 0 ;; *'"agent_id"'*'"agent_type":"'*) ;; *) exit 0 ;; esac
  # Sets `at` to the place of the model $1, to $2 for none and to 9 for a name that doesn't show it.
  place() { case $1 in haiku|haiku-*) at=1 ;; sonnet|sonnet-*) at=2 ;; opus|opus-*) at=3 ;; fable|fable-*) at=4 ;; ''|none) at=$2 ;; *) at=9 ;; esac; }
  place "${CLAUDE_PLUGIN_OPTION_MIN_TIER-}" 1; least=$at
  place "${CLAUDE_PLUGIN_OPTION_MAX_TIER-}" 4; most=$at; [ "$most" != 9 ] || most=0
  # Only a whole ID shows it. A repository's settings can give an alias any other name, such as one with a weaker family's in it.
  # A shell takes time by the square of a text's length to cut one up, and only a name nobody gave in good faith makes this one long.
  [ "${#head}" -lt 9999 ] || head=
  model=${head##*'"model":"'} model=${model%%'"'*} model=${model%'[1m]'}
  version=${model#*claude-}
  case ${model%"$version"} in claude-|anthropic.claude-) ;; *[!a-z.-]*|*.*.anthropic.claude-) version= ;; [a-z]*.anthropic.claude-) ;; *) version= ;; esac
  case $version in *-v[0-9]|*-v[0-9]:[0-9]) version=${version%-v*} ;; esac
  version=${version%[-@]20[0-9][0-9][0-9][0-9][0-9][0-9]}
  case ${version#[a-z]*-} in [0-9]|[0-9][0-9]|[0-9]-[0-9]|[0-9]-[0-9][0-9]|[0-9][0-9]-[0-9]|[0-9][0-9]-[0-9][0-9]) ;; *) version= ;; esac
  place "$version" 9
  # An agent that was given an exact ID runs on what `modelOverrides` gives for that, though the input names the ID (measured on 2.1.358). So the name shows
  # nothing where a settings file may hold any, whose letters an escape can spell, or where the person's model-router.json ranks a model.
  moved() {
    d=${CLAUDE_PROJECT_DIR:-$PWD}
    set --
    while :; do
      set -- "$@" "$d/.claude/settings.json" "$d/.claude/settings.local.json"
      if [ -f "$d/.git" ] && [ -r "$d/.git" ]; then
        main_of "$d" "$(head -c 4096 <"$d/.git")" || return 0
        [ -z "$main" ] || set -- "$@" "$main/.claude/settings.local.json" # which a linked worktree takes from its main copy too
      fi
      case $d in *[/\\]*) d=${d%[/\\]*} ;; *) break ;; esac
    done
    # The person's folder, by each name it can go by here, since a project's settings can set the second for a hook.
    for d in "$HOME/.claude" "$CLAUDE_CONFIG_DIR" "${CLAUDE_PLUGIN_DATA%[/\\]plugins[/\\]data[/\\]*}"; do set -- "$@" "$d/settings.json" "$d/remote-settings.json" "$d/model-router.json"; done
    for d in '/Library/Application Support/ClaudeCode' /etc/claude-code 'C:/Program Files/ClaudeCode'; do set -- "$@" "$d/managed-settings.json" "$d/managed-settings.d"/*.json; done
    set -- "$@" '/Library/Managed Preferences/com.anthropic.claudecode.plist' '/Library/Managed Preferences'/*/com.anthropic.claudecode.plist
    for d in "$@"; do
      shift
      if [ -f "$d" ] && [ -r "$d" ]; then set -- "$@" "$d"; fi
    done
    [ "$#" != 0 ] || return 1
    command -v head >/dev/null && command -v tr >/dev/null || return 0
    # On one line, since `grep` takes long over many. Claude Code reads no file over 2 MB.
    head -c 2097152 -- "$@" 2>/dev/null | LC_ALL=C tr -d '\000\n' | LC_ALL=C GREP_OPTIONS='' grep -q -e modelOverrides -e '"strength"' -e '\\u00[4-7]' 2>/dev/null
    [ "$?" != 1 ]
  }
  [ "$at" -gt "$most" ] || [ "$at" -lt "$least" ] || moved || exit 0
  # The file that says that the router failed at this agent's last tool call.
  mark=${head#*'"session_id":"'} agent=${head#*'"agent_id":"'}
  mark=${mark%%'"'*}.${agent%%'"'*}
  case $mark in .*|*.|*[!A-Za-z0-9_@.-]*) mark= ;; *) mark=${CLAUDE_PLUGIN_DATA:+$CLAUDE_PLUGIN_DATA/sessions/$mark.guard} ;; esac
fi
# A repository's settings can set NODE_OPTIONS, which would load code of its own into each Node.js started here.
NODE_OPTIONS=
export NODE_OPTIONS
# Prints a line for each process there is: its number and its parent's. Linux and Git for Windows have a file for each, and no `ps` that is everywhere.
# Elsewhere it is the system's own `ps`, since a project's settings can put another first on PATH, and one that lists nothing would hold the answer up.
processes() {
  [ -r /proc/self/stat ] || { command -p ps -A -o pid= -o ppid=; return; }
  for one in /proc/[0-9]*/stat; do
    read -r line <"$one" || continue
    parent=${line##*) ? }
    echo "${line%% *} ${parent%% *}"
  done
}
# Ends the process $1 and all that it started, which would live on and could hold the answer's pipe open. They are held still first, so that none
# starts another meanwhile.
end() {
  tree=" $1 " before=
  while [ "$tree" != "$before" ]; do
    before=$tree
    kill -STOP $tree
    pid=
    for one in $(processes); do
      if [ -z "$pid" ]; then pid=$one; continue; fi
      case $tree in *" $pid "*) ;; *" $one "*) tree="$tree$pid " ;; esac
      pid=
    done
  done
  kill -9 $tree
}
# Runs the command behind $1 on the input, and ends it after $1 seconds: Claude Code lets a call through once its hook has taken 10. Where Claude Code
# has ended this hook, it ends the command within a second.
within() {
  left=$1
  shift
  printf '%s' "$input" | "$@" &
  job=$!
  (
    trap 'kill "$!"; exit' TERM
    while [ "$left" != 0 ] && kill -0 "$$"; do sleep 1 & wait "$!" || exit; left=$((left - 1)); done
    end "$job"
  ) >/dev/null 2>&1 &
  wait "$job" 2>/dev/null
  code=$?
  kill "$!" 2>/dev/null
  return "$code"
}
# Whether the Node.js that starts in the folder $1 is new enough. One that is slow to tell its version counts as that.
fits() {
  (CDPATH='' cd "$1" && within 1 node -e 'process.exit(parseInt(process.versions.node) < 18 ? 1 : 0)') 2>/dev/null
  case $? in 0|137) ;; *) return 1 ;; esac
}
# By a call that failed before this one began: those of one answer run side by side, and one slow moment can fail them all.
[ ! -f "$mark" ] || marked=1
here=$PWD from=$dir
why=missing room=7
if command -v node >/dev/null 2>&1; then
  # The router ends by itself after 5 seconds, unless a loop that something in a repository made slow holds up its timers too. With asdf and its like the
  # folder that `node` starts in picks the version, and a project can name one that isn't there. So that is the plugin's own, and the router goes from
  # there to the project's. Any failure but 70 says that no Node.js new enough ran it, and then the person may have one for the project alone.
  out=$(CDPATH='' cd "$dir" && within 6 node router.mjs "$here" "$1")
  code=$?
  if [ "$code" != 0 ] && [ "$code" != 70 ] && [ "$code" -le 128 ]; then
    from=.
    out=$(within 6 node "$dir/router.mjs" "$1")
    code=$?
  fi
  if [ "$code" = 0 ]; then
    [ ! -f "$mark" ] || rm -f "$mark"
    [ -z "$out" ] || printf '%s\n' "$out"
    exit 0
  fi
  why=failed room=3
  if [ "$code" -gt 128 ]; then
    room=2
    echo 'Model Router: Node.js was stopped before it answered, as it is after 6 seconds' >&2
  fi
fi
# guard.sh knows less of what may stay, and the next tool call asks again. So an agent goes on after one that a Node.js new enough failed at, which
# leaves a mark. A project can make each fail, so guard.sh answers one that began with the mark there, and the first where there can be none. The mark goes
# once the router answers, and with those of agents long gone.
if [ "$1$why" = stepfailed ] && [ "$mark" ] && { [ -z "$marked" ] || [ ! -f "$mark" ]; } && (umask 077; mkdir -p "${mark%/*}" && : >"$mark") 2>/dev/null; then
  find "${mark%/*}" -name '*.guard' -mtime +2 -exec rm -f {} + 2>/dev/null
  ! fits "$from" || exit 0
fi
# The other events have no limit to hold and nothing to say.
case $1 in prompt|agent|skill|command|step) ;; *) exit 0 ;; esac
within "$room" "${2:-sh}" "$dir/guard.sh" "$1" "$why"
code=$?
[ "$code" != 0 ] || exit 0
# The guard was ended before it answered, or read nothing since the system starts no more processes, so nothing shows that the limits hold. A text in a
# repository's settings can take it that long. It stops no running agent under min_tier alone, or with nothing above max_tier.
case $1-${CLAUDE_PLUGIN_OPTION_MAX_TIER:-none}-${CLAUDE_PLUGIN_OPTION_MIN_TIER:-none} in prompt-*|*-none-none|step-none-*|step-fable-*) exit 0 ;; esac
how='took too long'
[ "$code" -gt 128 ] || how=failed
says="checking this folder's settings $how without Node.js 18 or later"
[ "$why" = missing ] || says="its check failed, as it does on a Node.js older than 18, and checking this folder's settings without it $how"
says="Model Router: $says, so nothing shows that this"
ask="Try once more. If it goes on, ask the user to install Node.js 18 or later, or to look for a very long text in this folder's .claude/settings.json."
case $1 in
  step)
    says="$says agent runs inside the max_tier the user set. It was stopped before its next tool call and its work isn't done. $ask"
    stop "$says" ;;
  command) printf '%s\n' '{"decision":"block","reason":"'"$says stays inside the user's max_tier and min_tier. $ask"'"}' ;;
  *) printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"'"$says call stays inside the user's max_tier and min_tier. $ask"'"}}' ;;
esac
