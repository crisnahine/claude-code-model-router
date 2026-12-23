#!/bin/sh
# guard.sh EVENT WHY, with the hook's input on stdin: what holds max_tier and min_tier where the router can't run, since Node.js isn't
# there (WHY is `missing`) or its check failed (`failed`). It reads with sed, grep and tr alone and routes nothing: under a limit it lets
# a call through only where the call itself shows a model inside, and says how to make the others so. With no limit it holds nothing.
event=$1
why=$2
dir=${0%/*}
input=$(cat)
nl='
'
tab=$(printf '\t')

# The user's Claude folder, and the one Claude Code keeps plugins in. A project's settings can set CLAUDE_CONFIG_DIR for a hook, and not
# CLAUDE_PLUGIN_DATA, which lies in both unless CLAUDE_CODE_PLUGIN_CACHE_DIR moved the plugins away.
data=${CLAUDE_PLUGIN_DATA-}
usual=${HOME-}/.claude
config=${CLAUDE_CONFIG_DIR:-$usual}
moved=${CLAUDE_CODE_PLUGIN_CACHE_DIR-}
case $moved in '~'/*) moved=${HOME-}/${moved#'~'/} ;; esac
case $data in
  */data/*) plugins=${data%/data/*} ;;
  *\\data\\*) plugins=${data%\\data\\*} ;;
  *) plugins=$config/plugins ;;
esac
if [ "$plugins" = "$usual/plugins" ] || [ "$plugins" != "${moved%/}" ]; then
  case $plugins in */plugins) config=${plugins%/plugins} ;; *\\plugins) config=${plugins%\\plugins} ;; esac
fi

# The folders a project's files lie in, one to a line: from the start folder up to the repository's root, and the main copy of a
# linked worktree. The home folder is no project, and its .claude is the user's own.
folders=
d=${CLAUDE_PROJECT_DIR:-$PWD}
case $d in *\\*) d=$(cd "$d" 2>/dev/null && pwd) || d=$PWD ;; esac
while [ -n "$d" ] && [ "$d" != "${HOME-}" ] && ! [ "$d/.claude" -ef "$config" ]; do
  folders="$folders$d/.claude$nl"
  if [ -f "$d/.git" ]; then
    link=$(sed -n 's/^gitdir: *//p' "$d/.git" 2>/dev/null)
    case $link in */.git/worktrees/*) folders="$folders${link%/.git/worktrees/*}/.claude$nl" ;; esac
  fi
  [ -e "$d/.git" ] && break
  case $d in */*) d=${d%/*} ;; *) d= ;; esac
done

# A settings file on one line, and nothing for one that isn't there. One that can't be read says so in a word no file holds.
flat() {
  [ -e "$1" ] || return 0
  { LC_ALL=C tr -d '\000\r' | LC_ALL=C tr '\n' ' '; } 2>/dev/null <"$1" || printf 'unread-file'
}
managed='/Library/Application Support/ClaudeCode
/etc/claude-code
C:/Program Files/ClaudeCode'
theirs= # what the project's files say
own=    # what the user's and the managed ones do, a line for each
IFS=$nl
for folder in $folders; do
  for file in "$folder/settings.json" "$folder/settings.local.json"; do theirs="$theirs$(flat "$file")$nl"; done
done
own=$(flat "$config/settings.json")$nl$(flat "$config/remote-settings.json")$nl
for folder in $managed; do
  for file in "$folder/managed-settings.json" "$folder/managed-settings.d"/*.json; do own="$own$(flat "$file")$nl"; done
done
unset IFS

# Sets `value` to an option, as its variable $1 or, where a project's file could have set that, as $2 is saved in the user's settings.
case $theirs in *CLAUDE_PLUGIN_OPTION_*|*claude_plugin_option_*|*\\u00*|*unread-file*) trusted= ;; *) trusted=1 ;; esac
option() {
  if [ -n "$trusted" ]; then value=$1
  else value=$(printf '%s' "$own" | sed -n 's/.*"'"$2"'" *: *"\([^"]*\)".*/\1/p' | tail -n 1); fi
  case $value in *[!abcdefghijklmnopqrstuvwxyz]*) value=$(printf '%s' "$value" | LC_ALL=C tr 'ABCDEFGHIJKLMNOPQRSTUVWXYZ' 'abcdefghijklmnopqrstuvwxyz' | tr -d ' \t\r\n') ;; esac
}
# Sets `rank` to a model's place, 0 for what is no tier.
rank() {
  case $1 in haiku) rank=1 ;; sonnet) rank=2 ;; opus) rank=3 ;; fable) rank=4 ;; *) rank=0 ;; esac
}
option "${CLAUDE_PLUGIN_OPTION_ROUTING_MODE-}" routing_mode
if [ "$value" = off ]; then cap=0 floor=0
else
  option "${CLAUDE_PLUGIN_OPTION_MAX_TIER-}" max_tier; rank "$value"; cap=$rank
  option "${CLAUDE_PLUGIN_OPTION_MIN_TIER-}" min_tier; rank "$value"; floor=$rank
  # The weakest model is no floor, and a cap under the floor wins.
  if [ "$floor" = 1 ] || { [ "$cap" -gt 0 ] && [ "$floor" -gt "$cap" ]; }; then floor=0; fi
fi
fits() {
  rank "$1"
  [ "$rank" -gt 0 ] && [ "$rank" -ge "$floor" ] && { [ "$cap" -eq 0 ] || [ "$rank" -le "$cap" ]; }
}
if [ "$why" = missing ]; then need="Model Router needs Node.js 18 or later on PATH, which isn't there"
else need="Model Router's check failed, as it does on a Node.js older than 18 (claude --debug shows why)"; fi
fix="install Node.js 18 or later, let Model Router's mod run, or set max_tier and min_tier to none in /config"

if [ "$event" = prompt ]; then
  [ "${CLAUDE_PLUGIN_OPTION_ROUTING_MODE-}" != off ] || exit 0
  id=${CLAUDE_CODE_SESSION_ID-}
  case $id in ''|*[!A-Za-z0-9-]*) exit 0 ;; esac
  [ -n "$data" ] && mkdir -p "$data/sessions" 2>/dev/null || exit 0
  # The file is this session's mark, so its second prompt says nothing.
  (set -C; : >"$data/sessions/$id.guard") 2>/dev/null || exit 0
  find "$data/sessions" -name '*.guard' -mtime +2 -exec rm -f {} + 2>/dev/null
  held=
  [ "$cap$floor" = 00 ] || held=" Your max_tier and min_tier still hold: an agent starts only when its call names a model inside them."
  printf '%s\n' '{"systemMessage":"Model Router is off in this session. '"$need"'.'"$held"' Installing Node.js 18 or later brings it back, and so does allowing its mod, which your organization'"'"'s settings may block."}'
  exit 0
fi
case $event in agent|skill|command) ;; *) exit 0 ;; esac
[ "$cap$floor" != 00 ] || exit 0

refuse() {
  if [ "$event" = command ]; then printf '%s\n' '{"decision":"block","reason":"'"$1"'"}'
  else printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"'"$1"'"}}'; fi
  exit 0
}
# The input with each string on a line of its own: with the escaped marks gone, every quote left opens or closes one.
strings=$(printf '%s' "$input" | tr '\n\r' '  ' | sed -e 's/\\\\//g' -e 's/\\"//g' -e 's/.*"tool_input" *: *{//' -e 's/" *: *"/":"/g' | tr '"' '\n')
# Prints the text the call gives each key named $1.
given() {
  printf '%s\n' "$strings" | sed -n '/^'"$1"'$/{n;/^:$/{n;p;};}'
}

if [ "$event" = agent ]; then
  inside=
  for tier in haiku sonnet opus fable; do
    if fits "$tier"; then inside="$inside${inside:+ or }\\\"$tier\\\""; fi
  done
  model=$(given model)
  [ "$(given subagent_type)" != fork ] ||
    refuse "$need, so nothing can tell whether this session's own model, which a fork runs on, is inside the user's max_tier and min_tier. An agent of another type with model: $inside starts."
  fits "$model" ||
    refuse "$need, so an agent starts only when its call names a model inside the user's max_tier and min_tier. Call it again with model: $inside."
  # A setting that runs the name on another model, or closes it, which leaves the call to the session's.
  moved=
  case ${CLAUDE_CODE_SUBAGENT_MODEL_FORCE-} in ''|0|false|no|off) ;; *) moved=CLAUDE_CODE_SUBAGENT_MODEL_FORCE ;; esac
  case $model in
    haiku) alias=${ANTHROPIC_DEFAULT_HAIKU_MODEL-} ;; sonnet) alias=${ANTHROPIC_DEFAULT_SONNET_MODEL-} ;;
    opus) alias=${ANTHROPIC_DEFAULT_OPUS_MODEL-} ;; *) alias=${ANTHROPIC_DEFAULT_FABLE_MODEL-} ;;
  esac
  case $alias in ''|*"$model"*) ;; *) moved='an ANTHROPIC_DEFAULT_*_MODEL variable' ;; esac
  IFS=$nl
  for text in $own$nl$theirs; do
    case $text in *modelOverrides*|*unread-file*|*policyHelper*) moved='modelOverrides, or a settings file that can'"'"'t be read here,' ;; esac
    # Each list as its own entries, between brackets.
    case $text in *availableModels*) list=$(printf '%s' "$text" | sed -n 's/.*"availableModels" *: *\[\([^]]*\)\].*/\1/p')
      case $list in *"\"$model\""*) ;; *) moved=availableModels ;; esac ;; esac
    case $text in *deniedModels*) list=$(printf '%s' "$text" | sed -n 's/.*"deniedModels" *: *\[\([^]]*\)\].*/[\1/p')
      case $list in ''|*"$model"*) moved=deniedModels ;; esac ;; esac
  done
  unset IFS
  [ -z "$moved" ] || refuse "$need, and $moved can run this agent on a model outside the user's max_tier and min_tier, so it can't start. Ask the user to $fix."
  exit 0
fi

# Whether a skill's file may say `context: fork`. This reads no YAML, so its front matter counts as saying so when its context key has
# anything but one other plain word, or when a line could spell the key another way and an escape or the word fork is there.
key="^[ $tab]*[\"']?context[\"']?[ $tab]*:"
forks() {
  head=$({ LC_ALL=C tr -d '\000' | LC_ALL=C tr '\r' '\n' | LC_ALL=C sed -n '/---/,$p' | LC_ALL=C sed '1!{/^---/q;}'; } 2>/dev/null <"$1") || return 0
  said=$(printf '%s\n' "$head" | LC_ALL=C grep -E "$key")
  if [ -n "$said" ]; then
    ! printf '%s\n' "$said" | LC_ALL=C grep -q -i -E "$key[ $tab]*[\"']?fork" || return 0
    ! printf '%s\n' "$said" | LC_ALL=C grep -q -v -E "$key[ $tab]+[\"']?[A-Za-z_-]+[\"']?[ $tab]*(#.*)?\$" || return 0
  fi
  printf '%s\n' "$head" | LC_ALL=C grep -q -E "^[ $tab]*([?!&{[]|[*][^ $tab]|<<|\"[^\"]*\\\\)" || return 1
  printf '%s\n' "$head" | LC_ALL=C grep -q -i -E 'fork|\\[xu]'
}

# A skill or a typed command. Only one with `context: fork` starts an agent, on a model no call carries.
if [ "$event" = skill ]; then name=$(given skill); else name=$(printf '%s' "$input" | sed -n 's/.*"command_name" *: *"\([^"]*\)".*/\1/p'); fi
name=${name#/}
files=
case $name in
  ''|*[!A-Za-z0-9._:-]*|*..*) ;;
  *:*)
    plugin=${name%%:*}
    leaf=${name##*:}
    IFS=$nl
    if [ "$plugin" = model-router ]; then roots=${dir%/*}
    else
      # Where it was installed, a skills folder that holds it whole, and a marketplace on this machine, which it runs from as it is now.
      roots=$(flat "$plugins/installed_plugins.json" | tr ',{}' '\n\n\n' | sed -n 's/.*"installPath" *: *"\([^"]*\)".*/\1/p' | grep "[/\\\\]$plugin[/\\\\]")$nl$config/skills/$plugin
      for shop in $(flat "$plugins/known_marketplaces.json" | tr ',{}' '\n\n\n' | sed -n 's/.*"installLocation" *: *"\([^"]*\)".*/\1/p'); do
        roots=$roots$nl$shop/$plugin$nl$shop/plugins/$plugin
      done
    fi
    for root in $roots; do files="$files$root/skills/$leaf/SKILL.md$nl$root/commands/$leaf.md$nl"; done ;;
  *)
    IFS=$nl
    for folder in $config$nl$folders; do files="$files$folder/skills/$name/SKILL.md$nl$folder/commands/$name.md$nl"; done ;;
esac
seen=
IFS=$nl
for file in $files; do
  [ -f "$file" ] || continue
  seen=1
  ! forks "$file" ||
    refuse "$need, and this skill starts an agent of its own on a model that nothing else holds to max_tier and min_tier, so it can't run. To run it, $fix."
done
unset IFS
# A person's own command that shows no such agent runs: most are Claude Code's.
[ "$event" = command ] || [ -n "$seen" ] ||
  refuse "$need, and no file shows whether this skill starts an agent outside the user's max_tier and min_tier, so it can't run. Ask the user to $fix, or to type the skill as a command."
exit 0
