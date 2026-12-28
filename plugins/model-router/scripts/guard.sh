#!/bin/sh
# guard.sh EVENT WHY, with the hook's input on stdin: what holds max_tier and min_tier where the router can't run, since Node.js isn't
# there (WHY is `missing`) or its check failed (`failed`). It reads with sed, grep, tr and awk and routes nothing. Under a limit it lets a
# call through only where the call itself shows a model inside, or where the file of a skill shows that it starts no agent, and refuses every
# other with what helps. With no limit it holds nothing.
event=$1
why=$2
dir=${0%/*}
input=$(cat) # to its end, or hook.sh writes to a pipe that nobody reads
# A project's settings can set variables for a hook. Under another encoding sed and tr stop at a letter they don't know, and macOS adds
# GREP_OPTIONS to each grep. Nor may a text read here be taken as a pattern for file names.
LC_ALL=C
export LC_ALL
unset GREP_OPTIONS
set -f
nl='
'

# An option's value as it counts.
plain() { printf '%s' "$1" | tr 'A-Z' 'a-z' | tr -d ' \t\r\n'; }
# Sets `rank` to a model's place, 0 for what is no tier.
rank() {
  case $1 in haiku) rank=1 ;; sonnet) rank=2 ;; opus) rank=3 ;; fable) rank=4 ;; *) rank=0 ;; esac
}
mode=$(plain "${CLAUDE_PLUGIN_OPTION_ROUTING_MODE-}")
# Where the system starts no more processes a text comes out empty, which shows nothing. This then ends with an error, and hook.sh refuses.
sure() { [ "$2" ] || case $1 in *[A-Za-z]*) exit 1 ;; esac; }
limit=$(plain "${CLAUDE_PLUGIN_OPTION_MAX_TIER-}"); sure "${CLAUDE_PLUGIN_OPTION_MAX_TIER-}" "$limit"; rank "$limit"; cap=$rank
limit=$(plain "${CLAUDE_PLUGIN_OPTION_MIN_TIER-}"); sure "${CLAUDE_PLUGIN_OPTION_MIN_TIER-}" "$limit"; rank "$limit"; floor=$rank
[ "$event" = prompt ] || [ "$cap$floor" != 00 ] || exit 0
# Claude Code lets a call through once its hook has taken 10 seconds, and a router that failed may have had 6 of them. So after 5 seconds, or
# 2 more, this opens no file, and one it didn't open shows nothing.
seconds() { date +%s 2>/dev/null || echo 0; }
began=$(seconds)
if [ "$why" = missing ]; then room=5; else room=2; fi
late() { [ "$(($(seconds) - began))" -ge "$room" ]; }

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
# The folders a project's files lie in, one to a line: from the start folder up to the repository's root, and the main copy of a
# linked worktree. The home folder is no project, and its .claude is the user's own, with the local settings of a session started there.
# `kinds` lists their folders of skills and of commands, where a worktree takes from the main copy the one it hasn't. `lost` says that nothing here tells
# where that copy is.
folders=
lost=
kinds=
home=
d=${CLAUDE_PROJECT_DIR:-$PWD}
case $d in *\\*) d=$(cd "$d" 2>/dev/null && pwd) || d=$PWD ;; esac
[ "$d/.claude" -ef "$config" ] && home=$config/settings.local.json
while [ -n "$d" ] && { [ -z "$folders" ] || ! [ "$d" -ef "${HOME-}" ]; } && ! [ "$d/.claude" -ef "$config" ]; do
  folders="$folders$d/.claude$nl"
  main=
  if [ -f "$d/.git" ] && [ -r "$d/.git" ]; then
    main_of "$d" "$(head -c 4096 2>/dev/null <"$d/.git" | tr -d '\000')" || lost=1
    [ -z "$main" ] || folders="$folders$main/.claude$nl"
  fi
  main=${main:-$d}
  case $d$main in *"$nl"*) lost=1 ;; esac # the lists here have a folder to a line
  for kind in skills commands; do
    if [ -d "$d/.claude/$kind" ]; then kinds="$kinds$d/.claude/$kind$nl"; else kinds="$kinds$main/.claude/$kind$nl"; fi
  done
  [ -e "$d/.git" ] && break
  case $d in */*) d=${d%/*} ;; *) d= ;; esac
done

# Whether $1 is a file that can be read, in time and whole: under $2 bytes. A repository can hold one that takes longer than Claude Code
# waits for a hook, or a link to /dev/zero.
small() { ! late && [ -f "$1" ] && [ -r "$1" ] && [ "$(($(head -c "$2" <"$1" | wc -c)))" -lt "$2" ]; } 2>/dev/null
# A settings file on one line, and nothing for one that isn't there. One that can't be read says so in a word no file holds.
flat() {
  [ -e "$1" ] || return 0
  small "$1" 262144 && { tr -d '\000\r' | tr '\n\t' '  '; } 2>/dev/null <"$1" || printf 'unread-file'
}
# On macOS and Linux a repository could hold a folder named `C:`, so the last of these is not looked for in the session's own folder.
cd "$dir" 2>/dev/null || cd /
managed='/Library/Application Support/ClaudeCode
/etc/claude-code
C:/Program Files/ClaudeCode'
theirs= # what the project's files say
own=    # what the user's and the managed ones do, a line for each
managed_kinds=
IFS=$nl
for folder in $folders; do
  for file in "$folder/settings.json" "$folder/settings.local.json"; do theirs="$theirs$(flat "$file")$nl"; done
done
# A repository can hold one of these in every folder, and all of them together take longer than Claude Code waits.
[ -z "$lost" ] && [ "${#theirs}" -lt 600000 ] || theirs=unread-file$nl
for file in "$config/settings.json" "$home" "$config/remote-settings.json"; do own="$own$(flat "$file")$nl"; done
for folder in $managed; do
  managed_kinds="$managed_kinds$folder/.claude/skills$nl$folder/.claude/commands$nl"
  set +f
  for file in "$folder/managed-settings.json" "$folder/managed-settings.d"/*.json; do own="$own$(flat "$file")$nl"; done
  set -f
done
unset IFS

# Claude Code writes what the person set over what a project's `env` says, so a project's value shows only for an option the person left
# alone. As max_tier that is one limit more, but not in the place of a min_tier that the person saved. To turn routing off or to set min_tier
# takes the person's own settings.
# Whether a project's file may set the option $1. An escape can spell any name, and a file that can't be read hold it. So may one where `grep` fails.
theirs_set() { printf '%s\n' "$theirs" | grep -q -i -E "CLAUDE_PLUGIN_OPTION_$1|"'\\u00[4-7]|unread-file'; [ "$?" != 1 ]; }
saved() { printf '%s\n' "$own" | sed -n 's/.*"model-router@[^"]*" *: *{[^}]*"'"$1"'" *: *"\([^"]*\)".*/\1/p' | tail -n 1; }
if [ "$mode" = off ] && theirs_set ROUTING_MODE; then mode=$(plain "$(saved routing_mode)"); fi
if [ "$floor" != 0 ] && theirs_set 'MIN_TIER" *:[ []*"([^"]*[ \\]|'"$limit"')'; then limit=$(plain "$(saved min_tier)"); rank "$limit"; floor=$rank; fi
limit=$(plain "${CLAUDE_PLUGIN_OPTION_MAX_TIER-}")
if [ "$cap" -gt 0 ] && [ "$cap" -lt "$floor" ] && theirs_set 'MAX_TIER" *:[ []*"([^"]*[ \\]|'"$limit"')'; then limit=$(plain "$(saved max_tier)"); rank "$limit"; cap=$rank; fi
if [ "$mode" = off ]; then cap=0 floor=0; fi
# The weakest model is no floor, and a cap under the floor wins.
if [ "$floor" = 1 ] || { [ "$cap" -gt 0 ] && [ "$floor" -gt "$cap" ]; }; then floor=0; fi
fits() {
  rank "$1"
  [ "$rank" -gt 0 ] && [ "$rank" -ge "$floor" ] && { [ "$cap" -eq 0 ] || [ "$rank" -le "$cap" ]; }
}
old='as it does on a Node.js older than 18 (claude --debug shows why)'
if [ "$why" = missing ]; then need="Model Router needs Node.js 18 or later on PATH, which isn't there"
else need="Model Router's check failed, $old"; fi
fix="install Node.js 18 or later, let Model Router's mod run, or set max_tier and min_tier to none in Model Router's options (/config in a terminal)"

# The input, cut by the sed command $1, with each string on a line of its own: with a ? for each escaped mark, every quote left opens or
# closes one.
strings() { printf '%s' "$input" | tr '\n\r' '  ' | sed -e 's/\\\\/?/g' -e 's/\\"/?/g' -e "$1" -e 's/" *: *"/":"/g' | tr '"' '\n'; }
# Prints the text that strings on stdin give each key named $1.
given() { sed -n '/^'"$1"'$/{n;/^:$/{n;p;};}'; }
# What stands before the call's own parameters says who calls. An agent can be named `tool_input` too, but no value has a colon behind it.
head='s/"tool_input" *:.*//'
# Prints the path of the conversation's transcript.
transcript() { strings "$head" | given transcript_path | tr '?' '/'; }

if [ "$event" = prompt ]; then
  [ "$mode" != off ] || exit 0
  id=${CLAUDE_CODE_SESSION_ID-}
  case $id in ''|*[!A-Za-z0-9-]*) exit 0 ;; esac
  umask 077
  # The file is this session's mark, so its second prompt says nothing. Where none can be made, an answer in the transcript shows that it isn't the first.
  mark=${data:+$data/sessions/$id.guard}
  if [ -z "$mark" ] || ! mkdir -p "$data/sessions" 2>/dev/null || ! (set -C; : >"$mark") 2>/dev/null; then
    [ ! -e "$mark" ] || exit 0
    ! grep -q '"type":"assistant"' "$(transcript)" 2>/dev/null || exit 0
  fi
  [ -z "$mark" ] || find "$data/sessions" -name '*.guard' -mtime +2 -exec rm -f {} + 2>/dev/null
  if [ "$why" = missing ]; then off="Model Router is off in this session. $need." back='Installing Node.js 18 or later brings it back'
  else off="Model Router's check failed at this prompt, $old. No agent is routed where it fails." back='If it goes on, installing Node.js 18 or later brings routing back'; fi
  held=
  [ "$cap$floor" = 00 ] || held=" Your max_tier and min_tier still hold: an agent starts only when its call names a model inside them."
  printf '%s\n' '{"systemMessage":"'"$off$held $back"', and so does allowing its mod, which your organization'"'"'s settings may block."}'
  exit 0
fi
[ "$cap$floor" != 00 ] || exit 0

stops= # what makes a refusal stop the agent whose call it is
refuse() {
  if [ "$event" = command ]; then printf '%s\n' '{"decision":"block","reason":"'"$1"'"}'
  else printf '%s\n' '{'"$stops"'"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"'"$1"'"}}'; fi
  exit 0
}
call='s/.*"tool_input" *: *{//'
# Sets `family` to the strongest tier that a model's name says itself, and to nothing where it says none. Mythos counts as Fable.
family() {
  family=
  for tier in haiku sonnet opus fable; do case $1 in *"$tier"*) family=$tier ;; esac; done
  case $1 in *mythos*) family=fable ;; esac
}

# A model's name as Claude Code reads it, with any [1m] in it at its end. One longer than any provider's shows as `?`, since a search through many
# blanks takes sed and awk time by their square.
names() { tr 'A-Z' 'a-z' | sed -e '/.\{255\}/s/.*/?/' -e '/\[1m]/{s///g;s/ *$/[1m]/;}' -e 's/^ *//' -e 's/ *$//' | tr -c ' -~\n' '?'; }
# What the settings in the text $1 give a model for, as KEY=MODEL: the ID that an entry of modelOverrides moves, or a variable that names a model.
# An escape can spell each letter of both. One that spells anything else, and a letter outside ASCII, shows as `?`, and so does a variable's list or map, of
# which Claude Code makes a text. Windows takes a variable in any case.
models() {
  printf '%s\n' "$1" | sed -e 's/\\\\/?/g' -e 's/\\"/?/g' -e 's/\\\//\//g' -e 's/" *: *"/":"/g' | tr '"' '\n' | awk '
    BEGIN { for (n = 32; n < 127; n++) letter[sprintf("%02x", n)] = n == 34 || n == 92 ? "?" : sprintf("%c", n) }
    { count = split($0, part, /\\u00/); printf "%s", part[1] }
    { for (n = 2; n <= count; n++) { hex = tolower(substr(part[n], 1, 2)); printf "%s%s", (hex in letter ? letter[hex] : "?"), substr(part[n], 3) }; print "" }' | awk -v id="$id" '
    function sets(name) { return tolower(name) ~ /^((anthropic_default_(haiku|sonnet|opus|fable)|claude_code_(workflow_)?subagent)_model|claude_code_subagent_model_force)$/ }
    /^ *: *[^ ]/ && sets(before) { print tolower(before) "=?" }
    before == ":" && (key == id || key ~ /^claude-[a-z0-9.@:-]*$/ || sets(key)) {
      model = length($0) > 254 ? "?" : tolower($0); long = gsub(/\[1m]/, "", model) ? "[1m]" : ""; gsub(/^ +| +$/, "", model); gsub(/[^ -~]|\\/, "?", model)
      print tolower(key) "=" model long
    }
    { key = before; before = $0 }
    END { print " read=" }'
}
# Sets `told` to the model that the input names ahead of the call, `project` to what a project's files give, and `mine` to what the person's do. What a
# project gives every agent stands behind `=:`, and what it gives every stage is left out, since Claude Code takes that from none (measured on 2.1.357). So
# is the value of the variable that forces the one for every agent on them, which is no model.
gather() {
  told=$(strings "$head" | given model | names)
  id=${told%"[1m]"}
  project=$nl$(models "$theirs" | sed -e 's/^\(claude_code_workflow_.*\)=.*/\1=-/' -e 's/^\(claude_code_subagent_model_force\)=.*/\1=-/' -e 's/^claude_code_subagent_model=/&:/')$nl
  mine=$nl$(models "$own" | sed '/^claude_code_/d')$nl
  # With no more processes, as above.
  case $project in *"$nl read=$nl"*) ;; *) exit 1 ;; esac
  case $mine in *"$nl read=$nl"*) ;; *) exit 1 ;; esac
  # The variables count as the person's, but for one that a project's file sets.
  for pair in "haiku=${ANTHROPIC_DEFAULT_HAIKU_MODEL-}" "sonnet=${ANTHROPIC_DEFAULT_SONNET_MODEL-}" "opus=${ANTHROPIC_DEFAULT_OPUS_MODEL-}" "fable=${ANTHROPIC_DEFAULT_FABLE_MODEL-}"; do
    name=anthropic_default_${pair%%=*}_model
    case $project in *"$nl$name="*) ;; *) mine="$mine$name=$(printf '%s' "${pair#*=}" | names)$nl" ;; esac
  done
}
# Sets `family` to what the model $1 counts as, as in the router: what its name says, else what the person's own settings give it for, one inside
# the limits before the others. The name counts as it is written, and only one that nobody wrote so goes by its other form, with [1m] or without.
# Else the session's own model is what `session_family` says, in the person's model-router.json or as an option that an older version saved.
latest= turns=
# Sets `latest` to the session's own model and `turns` to the one that its turn runs on, each behind a `=`, once. The transcript has a row for the first
# wherever that changes, and none where a skill or a fallback puts one turn on another (measured on 2.1.356 and 2.1.358). Without one, the last asked is both.
# Its object is the first in the row: one further in stands in the input or the result of a tool, where anybody can write it.
own_model() {
  [ -z "$latest" ] || return 0
  talk=$(transcript)
  [ ! -f "$talk" ] || latest=$(tail -c 2000000 "$talk" | grep -o -E '(^\{[^{]*"attachment":\{"type":"model","identity":\{"modelId|"requestedModel)":"[^"]*"' |
    awk -F '"' '/^[{]/ { own = $(NF - 1); turn = ""; next } { turn = $(NF - 1) } END { print turn; print (own == "" ? turn : own) }' | names)
  turns=${latest%%"$nl"*} latest=${latest##*"$nl"}
  turns="=${turns%"[1m]"}" latest="=${latest%"[1m]"}"
}
said=
# Sets `said` to that family, once, and to `none` where nothing says one.
own_family() {
  [ -z "$said" ] || return 0
  said=$(plain "$(flat "$config/model-router.json" | sed -n 's/.*"session_family" *: *"\([^"]*\)".*/\1/p')"); rank "$said"
  [ "$rank" = 0 ] && [ "$said" != none ] || return 0
  # That a saved one isn't above max_tier takes the person's own settings, as above. One under min_tier would keep an agent running too.
  said=$(plain "${CLAUDE_PLUGIN_OPTION_SESSION_FAMILY-}"); rank "$said"
  if [ "$rank" != 0 ] && { [ "$cap" = 0 ] || [ "$rank" -le "$cap" ]; } && theirs_set SESSION_FAMILY; then said=$(plain "$(saved session_family)"); rank "$said"; fi
  [ "$rank" != 0 ] || said=none
}
stands() {
  family "$1"
  [ -z "$family" ] && [ -n "$1" ] || return 0
  best=0 found= short=${1%"[1m]"}
  IFS=$nl
  for form in "$1" "$short" "${short}[1m]"; do
    [ -z "$found" ] || break
    for way in $mine; do
      case $way in *"=$form") family "${way%%=*}"; if fits "$family"; then rank=$((rank + 4)); fi; if [ "$rank" -gt "$best" ]; then best=$rank found=$family; fi ;; esac
    done
  done
  unset IFS
  if [ -z "$found" ]; then
    own_family
    if [ "$said" != none ]; then own_model; [ "$latest" != "=$short" ] || found=$said; fi
  fi
  family=$found
}
# Whether the model $1 is one of Claude's by its whole ID.
whole() {
  printf '%s\n' "${1%"[1m]"}" |
    grep -q -E '^(([a-z-]+\.)?anthropic\.)?claude-([a-z]+-[0-9]{1,2}(-[0-9]{1,2})?|[0-9]{1,2}(-[0-9]{1,2})?-[a-z]+)([-@]20[0-9]{6})?(-v[0-9]+(:[0-9]+)?)?$'
}
# Whether nobody but a project says what the model $1 is: its files give that name, or one that can't be read here, to an ID or a family, the person's
# own settings don't, and it is no whole ID. One that a project gives every agent counts as the same name does in its agent files.
odd() {
  short=${1%"[1m]"}
  case $mine in *"=$short$nl"*|*"=${short}[1m]$nl"*) return 1 ;; esac
  case $project in
    *"=$short$nl"*|*"=${short}[1m]$nl"*|*"?"*) ;;
    *"=:$short$nl"*|*"=:${short}[1m]$nl"*) stands "$1"; rank "$family"; [ "$rank" = 0 ]; return ;;
    *) return 1 ;;
  esac
  family "$1"; rank "$family"
  [ "$rank" = 0 ] || ! { [ "$short" = "$family" ] || whole "$1"; }
}
# Sets `family` to what an agent on the model $1 is sure to count as, before it starts.
judge() { if odd "$1"; then family=; else stands "$1"; fi; }

# An agent is about to use a tool, and the input names the model its last request asked for. One above max_tier stops, whatever started it. It may
# stay where nobody can place its model, and where a variable that no project's file sets names that one, as managed settings can. The one for every
# agent has to be forced on them, by no project either, and is a default else. Under min_tier nothing here tells whether a stronger one is open to it.
if [ "$event" = step ]; then
  case $cap in 0|4) exit 0 ;; esac # nothing is above the strongest
  gather
  case ${input%%'"tool_input":'*} in *'"model":"'[!\"]*) [ -n "$told" ] || exit 1 ;; esac
  most=0 ran= open= unranked= isMoved= moves=0
  # A whole ID in none of the families here is of a newer one, and nothing shows that it is inside. The session's own stays, as any name nobody can
  # place, and so does its turn's.
  count() {
    stands "$1"; rank "$family"
    if [ "$rank" = 0 ] && [ -n "$1" ] && { whole "$1" || [ "$?" != 1 ]; }; then
      own_model
      case "=${1%"[1m]"}" in "$latest"|"$turns") ;; *) family=${1%"[1m]"} rank=9 ;; esac
    fi
    if [ "$rank" -gt "$most" ]; then most=$rank ran=$family; fi
  }
  # The request ran on what modelOverrides give for the name told, once, by a key that spells it whole (measured on 2.1.358). A project's may not have
  # been loaded, so the strongest it could be counts, and it could be any where nobody can read a file or what a project's gives.
  IFS=$nl
  # Claude Code passes over a key of the person's that is no plain ID, and one that is no model's whole ID (measured on 2.1.358). So the name itself counts
  # too for an older one with no date, and for one with no minor version, which may be none's.
  case $id in *[!a-z0-9-]*) ;; *) for pair in $mine; do case $pair in "$id="*) isMoved=1; count "${pair#*=}" ;; esac; done ;; esac
  case $id in *mythos*|*[a-z]|*[a-z]-[0-9]|*[a-z]-[0-9][0-9]|*-4-[0-5]) isMoved= ;; esac
  [ -n "$isMoved" ] || count "$told"
  if odd "$told"; then unranked=1; fi
  IFS=$nl
  for pair in $project; do
    case $pair in "$id="*) moves=$((moves + 1)); count "${pair#*=}"; if odd "${pair#*=}"; then open=1; fi ;; esac
    # A file can repeat a key past any count.
    [ -z "$open" ] && [ "$moves" -lt 20 ] || { open=1; break; }
  done
  unset IFS
  case $theirs$own in *unread-file*) open=1 ;; esac
  if [ "$most" -le "$cap" ] && [ -z "$open$unranked" ]; then exit 0; fi
  case $(plain "${CLAUDE_CODE_SUBAGENT_MODEL_FORCE-}") in 1|true|yes|on) forced=${CLAUDE_CODE_SUBAGENT_MODEL-} ;; *) forced= ;; esac
  for pair in "subagent=$forced" "workflow_subagent=${CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL-}"; do
    name=$(printf '%s' "${pair#*=}" | names)
    stands "$name"
    if [ -z "$open$unranked" ] && [ "${family:-${name%"[1m]"}}" = "$ran" ]; then case $project in *"${nl}claude_code_${pair%%=*}_model"*) ;; *) exit 0 ;; esac; fi
  done
  where="ran on $ran, above the max_tier the user set"
  if [ -n "$unranked" ]; then where="ran on a name nobody can rank that this folder's settings may give, which counts as above the max_tier the user set"
  elif [ "$most" = 9 ]; then where="ran on $ran, of a family that nothing here knows, which counts as above the max_tier the user set"
  elif [ "$most" -le "$cap" ]; then where="may run on any model by the modelOverrides of a settings file, also above the max_tier the user set"; fi
  reason="Model Router: this agent $where ($(plain "$CLAUDE_PLUGIN_OPTION_MAX_TIER")), so it was stopped before its next tool call and its work isn't done. Start the work another way, on a model inside them, or ask the user to change them in Model Router's options (/config in a terminal)."
  stops='"continue":false,"stopReason":"'"$reason"'",'
  refuse "$reason"
fi

if [ "$event" = agent ]; then
  inside=
  for tier in haiku sonnet opus fable; do
    if fits "$tier"; then inside="$inside${inside:+ or }\\\"$tier\\\""; fi
  done
  model=$(strings "$call" | given model)
  # A fork runs on its conversation's model, which the input names ahead of the call, and an agent whose file has that name on the call's, so
  # both have to be inside. Claude Code takes `Fork`, `f-ork` and one with a line break for that name too.
  case $(strings "$call" | given subagent_type | tr 'A-Z' 'a-z' | tr -d ' _-') in fork|*\\*)
    gather
    judge "$told"
    fits "$family" ||
      refuse "$need, and nothing shows that this conversation's own model, which a fork runs on, is inside the user's max_tier and min_tier. An agent of another type with model: $inside starts." ;;
  esac
  fits "$model" ||
    refuse "$need, so an agent starts only when its call names a model inside the user's max_tier and min_tier. Call it again with model: $inside."
  # A setting that runs the name on another model, or closes it, which leaves the call to the session's.
  moved=
  case ${CLAUDE_CODE_SUBAGENT_MODEL_FORCE-} in ''|0|false|no|off) ;; *) moved=CLAUDE_CODE_SUBAGENT_MODEL_FORCE ;; esac
  case $model in
    haiku) alias=${ANTHROPIC_DEFAULT_HAIKU_MODEL-} ;; sonnet) alias=${ANTHROPIC_DEFAULT_SONNET_MODEL-} ;;
    opus) alias=${ANTHROPIC_DEFAULT_OPUS_MODEL-} ;; *) alias=${ANTHROPIC_DEFAULT_FABLE_MODEL-} ;;
  esac
  if [ -n "$alias" ]; then
    gather
    judge "$(printf '%s' "$alias" | names)"
    fits "$family" || moved='an ANTHROPIC_DEFAULT_*_MODEL variable'
  fi
  # Prints the list under the key $1 in `text`, in lower case: nothing where it is no list, or where the key is there twice.
  # To Claude Code the Kelvin sign is a k too.
  list() {
    case $text in *"\"$1\""*"\"$1\""*) return ;; esac
    printf '%s\n' "$text" | grep -o -E "\"$1\" *: *\\[([^]\"]*\"[^\"]*\")*[^]\"]*\\]" | awk '{ gsub(/\342\204\252/, "k"); print tolower($0) }'
  }
  IFS=$nl
  for text in $own$nl$theirs; do
    # An escape such as \u004f can spell one of these keys, or a model.
    case $text in *modelOverrides*|*policyHelper*|*\\u00[4-7]*|*unread-file*) moved='modelOverrides, or a settings file that can'"'"'t be read here,' ;; esac
    # The name runs where a list permits it and names none of its versions, which would close it, and where no list denies either.
    case $text in *'"availableModels"'*) list=$(list availableModels)
      others=$(printf '%s\n' "$list" | sed "s/\"$model\"//g")
      case $others in "$list"|*"$model"*|*\\*) moved=availableModels ;; esac ;; esac
    case $text in *'"deniedModels"'*) list=$(list deniedModels)
      case $list in ''|*"$model"*|*\\*) moved=deniedModels ;; esac ;; esac
  done
  unset IFS
  [ -z "$moved" ] || refuse "$need, and $moved can run this agent on a model outside the user's max_tier and min_tier, so it can't start. Ask the user to $fix."
  exit 0
fi

# A skill or a typed command. One with `context: fork` starts an agent, on a model no call carries. Claude Code says of a typed one where it
# comes from, and of its own only two start an agent.
called=
if [ "$event" = skill ]; then name=$(strings "$call" | given skill) from= called=1 fix="ask the user to $fix"
else name=$(strings '' | given command_name) from=$(strings '' | given command_source); fi
closed="$need, so under the user's max_tier and min_tier a skill or a command runs only where its file shows in plain lines that it starts no agent, and none shows that for this one. To run it, $fix."
name=${name#/}
case $from in builtin|bundled) case $name in code-review|review) refuse "$closed" ;; esac; exit 0 ;; esac
[ "$(strings '' | given expansion_type)" != mcp_prompt ] || exit 0
[ -z "$lost" ] || refuse "$closed"
case $name in ''|*[][*?\\/]*) refuse "$closed" ;; esac
[ "${#name}" -lt 255 ] || refuse "$closed" # which takes a search in it long, as in a model's

# Whether the file $1 shows that it starts no agent, which takes no front matter, or one whose keys each start a line and none is `context`.
# What is set in below a key belongs to that key. Any other sign, such as a quoted key, could hide this one. Answers 3 for a file that at
# times leaves its name to another: while it waits for its `paths`, where Claude may not call it, and where its text gives a skill another
# name, which Claude Code keeps for itself, or may: one that goes on below, has an escape, or a letter it reads as a plain one, such as ſ.
plainly() {
  small "$1" 65536 && tr '\000\r' '\001\n' <"$1" | awk -v called="$called" -v asked="$(printf '%s' "$name" | tr 'A-Z' 'a-z' | tr -cd 'a-z0-9')" '
    NR == 1 { sub(/^\357\273\277/, ""); if ($0 == "---") next; shown = !/^---/; exit }
    $0 == "---" { shown = 1; exit }
    /---/ { exit }
    /^[ \t]*(#|$)/ { next }
    keyed && /^([ \t]|- )/ { if (named) yields = 1; next }
    !/^[A-Za-z_][A-Za-z0-9_-]*:([ \t]|$)/ || tolower($1) == "context:" { exit }
    { keyed = 1; named = $1 == "name:" }
    named {
      name = tolower($0); sub(/[ \t]#.*/, "", name)
      if (name ~ /^name:[ \t]*[&*!]|\\/ ||
        name ~ /\302[\252\272]|\304\261|\305\277|[\312\313]|\341[\264-\266]|\342(\201[\261\277]|\202[\220-\234]|[\204\205\222\223])|\343(\215\263|\217\214)|\352\237|\357(\254|\274[\241-\272]|\275)|\360(\234|\235|\237[\204\205])/) yields = 1
      gsub(/[^a-z0-9]/, "", name)
      if (name != "name" asked && name ~ /^name(claudeapi$|workflowauthoring$|ship$|shiplocal$|steward$|anthropicskills)/) yields = 1
    }
    $1 == "paths:" || (called && $1 == "disable-model-invocation:" && $2 != "false") { yields = 1 }
    END { exit (shown ? (yields ? 3 : 0) : 1) }'
}
# Whether the folder $1 lists the name $2, spelled just so. On macOS and Windows other letters lead there too, which to Claude Code is
# another skill.
lists() { [ -n "$(find -L "$1/" -mindepth 1 -maxdepth 1 -name "$2" 2>/dev/null)" ]; }
# Looks at the file $2$3 in the folder $1, if it is there. Of all that have the name, each has to show that it starts no agent. `seen` lists
# those that do and that Claude Code loads: it takes no skill from the folder `synced` and none by the name `anthropic-skills`, which it keeps
# for those from claude.ai, no command in a folder `node_modules`, each in any case, and no link into the system's own folders.
seen=
low=$(printf '%s' ":$name" | tr 'A-Z' 'a-z' | sed -e 's/ſ/s/' -e 's/[^a-z0-9_-]*$//')
look() {
  [ -f "$1/$2$3" ] && lists "$1" "$2" || return 0
  plainly "$1/$2$3"
  case $? in 0) ;; 3) return ;; *) refuse "$closed" ;; esac
  case $low$3 in :synced/SKILL.md|:anthropic-skills|:anthropic-skills[:/]*|*:node_modules[!a-z0-9_/-]*) return ;; esac
  [ ! -L "$1/$2$3" ] || case $(df -P "$1/$2$3" 2>/dev/null) in *' /proc'|*' /proc/'*|*' /sys'|*' /sys/'*) return ;; esac
  seen="$seen$1/$2$3$nl"
}
# Looks for the command $2, which is a/b for `a:b`, in the folder of commands $1. A SKILL.md, in either case, hides the commands beside it,
# and in a folder of the command's name it goes by that name too. So does a file or a folder with the colon in its own name.
command_in() {
  at=$1 rest=$2
  while [ "$rest" != "${rest#*/}" ]; do
    ! late && ! lists "$at" "${rest%%/*}:*" || refuse "$closed"
    lists "$at" "${rest%%/*}" || return 0
    at=$at/${rest%%/*} rest=${rest#*/}
  done
  [ -z "$(find -L "$at/" "$at/$rest/" -maxdepth 1 -iname skill.md 2>/dev/null)" ] || refuse "$closed"
  look "$at" "$rest.md"
}

# Where it can lie. An organization can lock skills to plugins and its own, which leaves out its commands too.
own_kinds="$config/skills$nl$config/commands$nl"
every=$managed_kinds$own_kinds$kinds
case $from in
  policySettings) kinds=$managed_kinds ;;
  userSettings) kinds=$own_kinds ;;
  projectSettings) ;;
  plugin) kinds= ;;
  *) case $own in
    *strictPluginOnlyCustomization*|*unread-file*) kinds=$(printf '%s' "$managed_kinds" | grep '/skills$') ;;
    *) kinds=$every ;;
  esac ;;
esac
path=$(printf '%s' "$name" | tr ':' '/')
IFS=$nl
for folder in $kinds; do
  ! late || refuse "$closed"
  case $folder in */skills) look "$folder" "$name" /SKILL.md ;; *) command_in "$folder" "$path" ;; esac
done
# Else it is a plugin's. The guard knows one that Claude Code copied from a marketplace elsewhere, as its record of the installed plugins says,
# that the settings turn on, and that keeps its skills and commands in the usual folders, by names that need no other spelling.
plugin=${name%%:*}
values() { grep -o "\"$1\" *: *\"[^\"]*\"" | sed 's/.*"\([^"]*\)"$/\1/'; } # of each key $1 in the records on stdin
case $seen$from:$name in :*:*|plugin:*)
  roots=
  says=$(printf '%s' "$own$theirs" | tr -d ' ')
  shops=$(flat "$plugins/known_marketplaces.json" | tr -d ' ')
  records=$(flat "$plugins/installed_plugins.json" | sed -e 's/\\\\/\//g' -e 's/"[^"]*@[^"]*" *: *\[/\
&/g')
  if [ "$plugin" = model-router ]; then roots=${dir%/*}; else
    for copy in $records; do
      case $copy in "\"$plugin@"*) ;; *) continue ;; esac
      shop=${copy#*@}
      shop="${shop%%\"*}\":"
      case $says in *"\"$plugin@$shop"[f[]*|*\\u00[2-7]*|*unread-file*) refuse "$closed" ;; *"\"$plugin@${shop}true"*) ;; *) refuse "$closed" ;; esac
      shop="\"$shop{\"source\":{\"source\":"
      case $shops in *"$shop\"git"*|*"$shop\"url\""*) ;; *) refuse "$closed" ;; esac
      case $copy in *'"commands"'*|*\\*) refuse "$closed" ;; *'"entryDeclarations"'*) ;; *) refuse "$closed" ;; esac
      here=$(for at in $(printf '%s\n' "$copy" | values projectPath); do for folder in $folders; do ! [ "$at" -ef "${folder%/.claude}" ] || echo here; done; done)
      case $here$copy in here*|*'"user"'*|*'"managed"'*) ;; *) refuse "$closed" ;; esac
      roots=$roots$(printf '%s\n' "$copy" | values installPath)$nl
    done
  fi
  # Another can have the name as well: one with another ID, one in a folder of skills, or one with no record, which runs where it lies. More
  # than one `find` takes, or than a million bytes, blanks too, count as one that has it.
  others=$(printf '%s\n' "$records" | awk -v id="\"$plugin@" 'index($0, id) != 1' | values installPath | sed 's/$/\/.claude-plugin\/plugin.json/')
  text=$({ find -L $others -maxdepth 0 -type f -exec cat {} +
    for folder in "$config" $folders; do
      set +f; find -L "$folder"/skills/*/.claude-plugin/plugin.json "$folder"/skills/.[!.]*/.claude-plugin/plugin.json -maxdepth 0 -type f -exec cat {} +
      [ $? -lt 126 ] || printf unread-file; set -f
    done; } 2>/dev/null | head -c 1000000 | tr '\000\t\r\n' '    ')
  [ "${#text}" -lt 1000000 ] || refuse "$closed"
  case $(printf '%s' "$text" | tr -d ' ') in *"\"name\":\"$plugin\""*|*\\u00[4-7]*|*unread-file*) refuse "$closed" ;; esac
  for id in $(printf '%s' "$says" | tr '"' '\n' | awk '/^:true/ && before ~ /@/ { print (length(before) > 254 ? "?" : before) } { before = $0 }'); do
    ! late && [ "$id" != '?' ] || refuse "$closed"
    case $records:$shops in *"\"$id\""*:*) ;; *"\"${id#*@}\":{\"source\":{\"source\":\""[df]*) refuse "$closed" ;; esac
  done
  name=${name#*:} path=${path#*/} every=
  for root in $roots; do
    every=$every$root/skills$nl$root/commands$nl
    case $(flat "$root/.claude-plugin/plugin.json" | tr -d ' ') in
      *'"commands":'*|*'"dependencies":'*|*\\u00[4-7]*) refuse "$closed" ;;
      ''|*"\"name\":\"$plugin\""*) ;;
      *) refuse "$closed" ;;
    esac
    # A SKILL.md right in the folder hides the others, and what a link leads to can lie outside the plugin, from where nothing is loaded.
    [ ! -e "$root/skills/SKILL.md" ] && [ -z "$(find -L "$root/skills/" -mindepth 1 -maxdepth 1 -type d -name '*[!A-Za-z0-9_-]*' 2>/dev/null)" ] || refuse "$closed"
    for file in "$root/skills/$name/SKILL.md" "$root/commands/$path.md"; do until [ "$file" = "$root" ]; do
      [ ! -L "$file" ] || refuse "$closed"; file=${file%/*}
    done; done
    look "$root/skills" "$name" /SKILL.md
    command_in "$root/commands" "$path"
  done ;;
esac
# One that no folder here holds may be Claude Code's own, which runs once the person types it, but for the two that start an agent.
case $seen$called$low in 1:*:*|1:code-review|1:review|1:synced) ;; 1*) closed="${closed%.}, or to type it as a command." ;; esac
[ -n "$seen" ] || refuse "$closed"
# Claude Code loads a file once, by the first name that leads to it. So where a link gives one of these another name in the same folders, the
# name asked for may be left to a file this doesn't know. A name with a line break in it shows as a line that starts elsewhere.
for folder in $every; do
  case $folder in */skills) deep=2 ;; *) deep=99 ;; esac
  count=0
  for one in $(find -L "$folder" -maxdepth "$deep" 2>/dev/null | head -n 5000); do
    count=$((count + 1))
    case $one in "$folder/$name/SKILL.md"|"$folder/$path.md") continue ;; "$folder"*) ;; *) refuse "$closed" ;; esac
    for file in $seen; do ! [ "$one" -ef "$file" ] || refuse "$closed"; done
  done
  [ "$count" -lt 5000 ] && ! late || refuse "$closed"
done
exit 0
